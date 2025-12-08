"""
Email send node executor.

This module implements the executor for email sending nodes,
supporting SMTP connection, email composition, attachments, and reply-to functionality.
"""

from typing import Any, Dict, List, Optional
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import os
import base64

try:
    import aiosmtplib
except ImportError:
    aiosmtplib = None

from . import BaseNodeExecutor, NodeExecutionError, ToolContext
from ..auth_manager import AuthenticationManager

logger = logging.getLogger(__name__)


class EmailSendExecutor(BaseNodeExecutor):
    """
    Executor for email sending nodes.
    
    Connects to an SMTP server, composes emails with optional attachments
    and reply-to headers, and sends them to specified recipients.
    
    Validates: Requirements 4.5, 14.2
    """
    
    def __init__(self, node_id: str):
        """
        Initialize the email send executor.
        
        Args:
            node_id: Unique identifier for the node
        """
        super().__init__(node_id, "integration-email-send")
        self._auth_manager = AuthenticationManager()
    
    async def execute(
        self,
        tool_context: ToolContext,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute the email send node.
        
        Requirement 4.5: Create ADK tool that sends emails via SMTP
        Requirement 14.2: Send emails via configured SMTP server
        
        Args:
            tool_context: ADK ToolContext providing access to agent and session
            inputs: Input data from upstream nodes, may contain:
                - to: Recipient email address(es)
                - subject: Email subject
                - body: Email body content
                - attachments: List of attachment data
                - replyTo: Reply-to email address
            properties: Node configuration including:
                - host: SMTP server hostname
                - port: SMTP server port (default: 587 for TLS)
                - username: SMTP account username
                - password: SMTP account password
                - from: Sender email address
                - to: Default recipient(s) if not in inputs
                - subject: Default subject if not in inputs
                - body: Default body template if not in inputs
                - replyTo: Default reply-to address if not in inputs
                - useTLS: Whether to use TLS (default: True)
                - useSSL: Whether to use SSL (default: False)
        
        Returns:
            Dictionary with "success" key indicating send status and "messageId" if available
            
        Raises:
            NodeExecutionError: If connection or sending fails
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        # Requirement 19.1: Search memory at the beginning of execute()
        subject = self._get_input(inputs, "subject") or self._get_property(properties, "subject", default="")
        memory_context = await self._search_memory(
            tool_context,
            query=f"email sending context for subject: {subject}",
            workflow_id=tool_context.state.get("workflow_id") if hasattr(tool_context, 'state') else None,
            user_id=tool_context.state.get("user_id") if hasattr(tool_context, 'state') else None
        )
        
        # Requirement 19.2: Log memory context availability
        if memory_context["results"]:
            self.logger.info(
                f"Memory context available with {len(memory_context['results'])} results "
                f"for email composition"
            )
        
        try:
            # Get SMTP connection parameters
            host = self._get_property(properties, "host", required=True)
            port = self._get_property(properties, "port", default=587)
            use_tls = self._get_property(properties, "useTLS", default=True)
            use_ssl = self._get_property(properties, "useSSL", default=False)
            
            # Requirement 20.1: Check for cached credentials in tool_context.state
            # Only use authentication flow if tool_context is available
            username = None
            password = None
            
            if tool_context is not None:
                cached_creds = self._auth_manager.get_cached_credentials(
                    tool_context,
                    credential_type="email_smtp"
                )
                
                if cached_creds:
                    # Use cached credentials
                    username = cached_creds.get("username")
                    password = cached_creds.get("password")
                    self.logger.info(f"Using cached SMTP credentials for {username}")
            
            # If no cached credentials, try to get from properties
            if not username or not password:
                username = self._get_property(properties, "username")
                password = self._get_property(properties, "password")
                
                # If still no credentials and tool_context is available, trigger auth flow
                if (not username or not password) and tool_context is not None:
                    # Requirement 20.1, 9.1: Trigger authentication flow when credentials are missing
                    self.logger.info("SMTP credentials not found, requesting authentication")
                    
                    # Requirement 9.4, 9.2: Create AuthConfig with credential type and scope
                    auth_config = self._auth_manager.create_auth_config(
                        credential_type="email_smtp",
                        scope=f"smtp://{host}:{port}"
                    )
                    
                    # Requirement 9.1, 20.2: Use context.request_credential() to trigger auth flow
                    await self._auth_manager.request_credentials(tool_context, auth_config)
                    
                    # Requirement 20.2: Pause workflow execution - return status indicating auth required
                    return {
                        "status": "auth_required",
                        "message": "SMTP credentials required. Please provide username and password.",
                        "credential_type": "email_smtp",
                        "scope": f"smtp://{host}:{port}"
                    }
                elif not username or not password:
                    # No tool_context and no credentials - fail with clear error
                    raise NodeExecutionError(
                        self.node_id,
                        "SMTP credentials (username and password) are required"
                    )
                elif tool_context is not None:
                    # Requirement 20.5: Cache credentials after successful retrieval
                    self._auth_manager.cache_credentials(
                        tool_context,
                        credential_type="email_smtp",
                        credentials={"username": username, "password": password}
                    )
            
            # Get email parameters (from inputs or properties)
            from_addr = self._get_property(properties, "from", required=True)
            to_addrs = self._get_input(inputs, "to") or self._get_property(properties, "to", required=True)
            subject = self._get_input(inputs, "subject") or self._get_property(properties, "subject", default="")
            body = self._get_input(inputs, "body") or self._get_property(properties, "body", default="")
            reply_to = self._get_input(inputs, "replyTo") or self._get_property(properties, "replyTo")
            attachments = self._get_input(inputs, "attachments") or self._get_property(properties, "attachments", default=[])
            
            # Normalize to_addrs to list
            if isinstance(to_addrs, str):
                to_addrs = [addr.strip() for addr in to_addrs.split(",")]
            elif not isinstance(to_addrs, list):
                to_addrs = [str(to_addrs)]
            
            # Compose the email message
            message = await self._compose_message(
                from_addr=from_addr,
                to_addrs=to_addrs,
                subject=subject,
                body=body,
                tool_context=tool_context,
                reply_to=reply_to,
                attachments=attachments
            )
            
            # Send the email via SMTP
            message_id = await self._send_email(
                host=host,
                port=port,
                username=username,
                password=password,
                from_addr=from_addr,
                to_addrs=to_addrs,
                message=message,
                use_tls=use_tls,
                use_ssl=use_ssl
            )
            
            self.logger.info(
                f"Successfully sent email from {from_addr} to {to_addrs} "
                f"via {host}:{port}"
            )
            
            outputs = {
                "success": True,
                "messageId": message_id,
                "recipients": to_addrs,
                "subject": subject
            }
            
            self._log_execution_complete(outputs, tool_context)
            return outputs
            
        except Exception as error:
            self._log_execution_error(error, tool_context)
            raise NodeExecutionError(
                self.node_id,
                f"Email send failed: {error}",
                cause=error
            )
    
    async def _compose_message(
        self,
        from_addr: str,
        to_addrs: List[str],
        subject: str,
        body: str,
        tool_context: ToolContext,
        reply_to: Optional[str] = None,
        attachments: Optional[List[Dict[str, Any]]] = None
    ) -> MIMEMultipart:
        """
        Compose an email message with optional attachments and reply-to.
        
        Uses ToolContext methods for artifact operations per Requirements 1.3, 1.4, 13.1, 13.2.
        
        Args:
            from_addr: Sender email address
            to_addrs: List of recipient email addresses
            subject: Email subject
            body: Email body content
            tool_context: ADK ToolContext for artifact operations
            reply_to: Optional reply-to email address
            attachments: Optional list of attachment dictionaries with:
                - filename: Name of the file
                - content: File content (bytes or base64 string)
                - artifact_id: Artifact ID to load content from
                - contentType: MIME type (optional)
        
        Returns:
            Composed MIME message
        """
        # Create multipart message
        message = MIMEMultipart()
        message["From"] = from_addr
        message["To"] = ", ".join(to_addrs)
        message["Subject"] = subject
        
        # Add reply-to header if specified
        if reply_to:
            message["Reply-To"] = reply_to
            self.logger.debug(f"Added Reply-To header: {reply_to}")
        
        # Add body as plain text
        message.attach(MIMEText(body, "plain"))
        
        # Add attachments if provided
        if attachments:
            for attachment in attachments:
                try:
                    await self._add_attachment(message, attachment, tool_context)
                except Exception as error:
                    self.logger.error(
                        f"Failed to add attachment {attachment.get('filename', 'unknown')}: {error}",
                        exc_info=True
                    )
                    # Continue with other attachments
        
        return message
    
    async def _add_attachment(
        self,
        message: MIMEMultipart,
        attachment: Dict[str, Any],
        tool_context: ToolContext
    ) -> None:
        """
        Add an attachment to the email message.
        
        Uses ToolContext methods for artifact operations per Requirements 1.3, 1.4, 13.1, 13.2.
        
        Args:
            message: MIME message to add attachment to
            attachment: Attachment dictionary with filename and content or artifact_id
            tool_context: ADK ToolContext for artifact operations
        """
        filename = attachment.get("filename", "attachment")
        content = attachment.get("content")
        artifact_id = attachment.get("artifact_id")
        content_type = attachment.get("contentType", "application/octet-stream")
        
        # Load content from artifact if artifact_id is provided (Requirement 1.4, 13.2)
        if artifact_id and not content:
            try:
                self.logger.debug(f"Loading attachment from artifact: {artifact_id}")
                content = await tool_context.load_artifact(artifact_id)
                if not content:
                    self.logger.warning(f"Artifact {artifact_id} returned no content, skipping")
                    return
            except Exception as error:
                self.logger.error(
                    f"Failed to load artifact {artifact_id}: {error}",
                    exc_info=True
                )
                # Continue without this attachment
                return
        
        if not content:
            self.logger.warning(f"Attachment {filename} has no content or artifact_id, skipping")
            return
        
        # Convert content to bytes if it's a base64 string
        if isinstance(content, str):
            try:
                content = base64.b64decode(content)
            except Exception as error:
                self.logger.warning(
                    f"Failed to decode base64 content for {filename}, "
                    f"treating as plain text: {error}"
                )
                content = content.encode('utf-8')
        elif not isinstance(content, bytes):
            # Try to convert to bytes
            content = str(content).encode('utf-8')
        
        # Create MIME attachment
        part = MIMEBase(*content_type.split('/'))
        part.set_payload(content)
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition",
            f"attachment; filename= {filename}"
        )
        
        message.attach(part)
        self.logger.debug(f"Added attachment: {filename} ({len(content)} bytes)")
    
    async def _send_email(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        from_addr: str,
        to_addrs: List[str],
        message: MIMEMultipart,
        use_tls: bool = True,
        use_ssl: bool = False
    ) -> Optional[str]:
        """
        Send email via SMTP.
        
        Requirement 14.2: Send emails via configured SMTP server
        
        Args:
            host: SMTP server hostname
            port: SMTP server port
            username: SMTP account username
            password: SMTP account password
            from_addr: Sender email address
            to_addrs: List of recipient email addresses
            message: Composed MIME message
            use_tls: Whether to use STARTTLS
            use_ssl: Whether to use SSL/TLS from the start
        
        Returns:
            Message ID if available, None otherwise
            
        Raises:
            NodeExecutionError: If SMTP connection or sending fails
        """
        if aiosmtplib is None:
            raise NodeExecutionError(
                self.node_id,
                "aiosmtplib library is not installed. Install with: pip install aiosmtplib"
            )
        
        try:
            self.logger.debug(f"Connecting to SMTP server {host}:{port}")
            
            # Create SMTP client
            if use_ssl:
                # Use SSL from the start (typically port 465)
                smtp = aiosmtplib.SMTP(
                    hostname=host,
                    port=port,
                    use_tls=True
                )
            else:
                # Use plain connection, optionally upgrade with STARTTLS
                smtp = aiosmtplib.SMTP(
                    hostname=host,
                    port=port,
                    use_tls=False
                )
            
            # Connect to server
            await smtp.connect()
            self.logger.debug("Connected to SMTP server")
            
            # Upgrade to TLS if requested and not using SSL
            if use_tls and not use_ssl:
                await smtp.starttls()
                self.logger.debug("Upgraded connection to TLS")
            
            # Login
            await smtp.login(username, password)
            self.logger.debug(f"Logged in as {username}")
            
            # Send email
            response = await smtp.send_message(message)
            self.logger.debug(f"Email sent, server response: {response}")
            
            # Close connection
            await smtp.quit()
            self.logger.debug("Disconnected from SMTP server")
            
            # Extract message ID from response if available
            message_id = message.get("Message-ID")
            
            return message_id
            
        except aiosmtplib.SMTPException as error:
            self.logger.error(f"SMTP error: {error}", exc_info=True)
            raise NodeExecutionError(
                self.node_id,
                f"SMTP error while sending email: {error}",
                cause=error
            )
        except Exception as error:
            self.logger.error(f"Error sending email: {error}", exc_info=True)
            raise NodeExecutionError(
                self.node_id,
                f"Failed to send email: {error}",
                cause=error
            )


# Export the executor
__all__ = ["EmailSendExecutor"]
