"""
Email polling node executor.

This module implements the executor for email polling nodes,
supporting IMAP connection, email retrieval, and LLM-based filtering.
"""

from typing import Any, Dict, List, Optional
import logging
import asyncio
import email
from email.message import Message
from datetime import datetime

try:
    import aioimaplib
except ImportError:
    aioimaplib = None

from . import BaseNodeExecutor, NodeExecutionError, ToolContext
from ..auth_manager import AuthenticationManager

logger = logging.getLogger(__name__)


class EmailPollExecutor(BaseNodeExecutor):
    """
    Executor for email polling nodes.
    
    Connects to an email server via IMAP, retrieves emails, applies
    LLM-based filtering to identify relevant messages, and optionally
    marks emails as read.
    
    Validates: Requirements 6.1, 6.2, 6.3, 6.4, 6.5
    """
    
    def __init__(self, node_id: str, llm_instance: Any = None):
        """
        Initialize the email poll executor.
        
        Args:
            node_id: Unique identifier for the node
            llm_instance: Optional pre-configured LLM instance for filtering
        """
        super().__init__(node_id, "integration-email-poll")
        self.llm_instance = llm_instance
        self._imap_client = None
        self._auth_manager = AuthenticationManager()
    
    async def execute(
        self,
        tool_context: ToolContext,
        inputs: Dict[str, Any],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute the email polling node.
        
        Requirement 6.2: Connect to email server using configured credentials
        Requirement 6.3: Apply LLM filter to retrieved emails
        Requirement 6.4: Return matching emails
        
        Args:
            tool_context: ADK ToolContext providing access to agent and session
            inputs: Input data from upstream nodes (typically empty for polling)
            properties: Node configuration including:
                - host: IMAP server hostname
                - port: IMAP server port (default: 993 for SSL)
                - username: Email account username
                - password: Email account password
                - folder: Email folder to poll (default: "INBOX")
                - filterInstruction: LLM instruction for filtering emails
                - markAsRead: Whether to mark retrieved emails as read (default: False)
                - maxEmails: Maximum number of emails to retrieve (default: 10)
        
        Returns:
            Dictionary with "selectedEmail" key containing the first matching email,
            or "emails" key containing all matching emails
            
        Raises:
            NodeExecutionError: If connection or retrieval fails
        """
        self._log_execution_start(inputs, properties, tool_context)
        
        # Requirement 19.1: Search memory at the beginning of execute()
        filter_instruction = self._get_property(properties, "filterInstruction")
        memory_context = await self._search_memory(
            tool_context,
            query=f"email filtering context: {filter_instruction if filter_instruction else 'general email processing'}",
            workflow_id=tool_context.state.get("workflow_id") if hasattr(tool_context, 'state') else None,
            user_id=tool_context.state.get("user_id") if hasattr(tool_context, 'state') else None
        )
        
        # Requirement 19.2: Log memory context availability
        if memory_context["results"]:
            self.logger.info(
                f"Memory context available with {len(memory_context['results'])} results "
                f"for email filtering"
            )
        
        try:
            # Requirement 6.2: Get connection parameters
            host = self._get_property(properties, "host", required=True)
            port = self._get_property(properties, "port", default=993)
            folder = self._get_property(properties, "folder", default="INBOX")
            
            # Requirement 20.1: Check for cached credentials in tool_context.state
            # Only use authentication flow if tool_context is available
            username = None
            password = None
            
            if tool_context is not None:
                cached_creds = self._auth_manager.get_cached_credentials(
                    tool_context,
                    credential_type="email_imap"
                )
                
                if cached_creds:
                    # Use cached credentials
                    username = cached_creds.get("username")
                    password = cached_creds.get("password")
                    self.logger.info(f"Using cached IMAP credentials for {username}")
            
            # If no cached credentials, try to get from properties
            if not username or not password:
                username = self._get_property(properties, "username")
                password = self._get_property(properties, "password")
                
                # If still no credentials and tool_context is available, trigger auth flow
                if (not username or not password) and tool_context is not None:
                    # Requirement 20.1, 9.1: Trigger authentication flow when credentials are missing
                    self.logger.info("IMAP credentials not found, requesting authentication")
                    
                    # Requirement 9.4, 9.2: Create AuthConfig with credential type and scope
                    auth_config = self._auth_manager.create_auth_config(
                        credential_type="email_imap",
                        scope=f"imap://{host}:{port}"
                    )
                    
                    # Requirement 9.1, 20.2: Use context.request_credential() to trigger auth flow
                    await self._auth_manager.request_credentials(tool_context, auth_config)
                    
                    # Requirement 20.2: Pause workflow execution - return status indicating auth required
                    return {
                        "status": "auth_required",
                        "message": "IMAP credentials required. Please provide username and password.",
                        "credential_type": "email_imap",
                        "scope": f"imap://{host}:{port}"
                    }
                elif not username or not password:
                    # No tool_context and no credentials - fail with clear error
                    raise NodeExecutionError(
                        self.node_id,
                        "IMAP credentials (username and password) are required"
                    )
                elif tool_context is not None:
                    # Requirement 20.5: Cache credentials after successful retrieval
                    self._auth_manager.cache_credentials(
                        tool_context,
                        credential_type="email_imap",
                        credentials={"username": username, "password": password}
                    )
            
            # Get filtering and processing options
            filter_instruction = self._get_property(properties, "filterInstruction")
            mark_as_read = self._get_property(properties, "markAsRead", default=False)
            max_emails = self._get_property(properties, "maxEmails", default=10)
            
            # Connect to email server and retrieve emails
            emails = await self._retrieve_emails(
                host=host,
                port=port,
                username=username,
                password=password,
                folder=folder,
                max_emails=max_emails
            )
            
            self.logger.info(f"Retrieved {len(emails)} emails from {host}")
            
            # Requirement 6.3: Apply LLM filter if configured
            if filter_instruction and emails:
                matching_emails = await self._filter_emails_with_llm(
                    tool_context,
                    emails,
                    filter_instruction
                )
                self.logger.info(
                    f"LLM filter matched {len(matching_emails)} of {len(emails)} emails"
                )
            else:
                matching_emails = emails
            
            # Mark emails as read if requested
            if mark_as_read and matching_emails:
                await self._mark_emails_as_read(matching_emails)
            
            # Requirement 6.4: Return matching emails
            # Return first matching email as "selectedEmail" for workflow trigger
            outputs = {
                "selectedEmail": matching_emails[0] if matching_emails else None,
                "emails": matching_emails,
                "totalRetrieved": len(emails),
                "totalMatched": len(matching_emails)
            }
            
            self._log_execution_complete(outputs, tool_context)
            return outputs
            
        except Exception as error:
            self._log_execution_error(error, tool_context)
            raise NodeExecutionError(
                self.node_id,
                f"Email polling failed: {error}",
                cause=error
            )
        finally:
            # Clean up connection
            await self._disconnect()
    
    async def _retrieve_emails(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        folder: str,
        max_emails: int
    ) -> List[Dict[str, Any]]:
        """
        Connect to IMAP server and retrieve emails.
        
        Requirement 6.2: Connect using configured host, port, username, password
        
        Args:
            host: IMAP server hostname
            port: IMAP server port
            username: Email account username
            password: Email account password
            folder: Email folder to poll
            max_emails: Maximum number of emails to retrieve
        
        Returns:
            List of email dictionaries with parsed content
            
        Raises:
            NodeExecutionError: If connection or retrieval fails
        """
        if aioimaplib is None:
            raise NodeExecutionError(
                self.node_id,
                "aioimaplib library is not installed. Install with: pip install aioimaplib"
            )
        
        try:
            # Connect to IMAP server
            self.logger.debug(f"Connecting to IMAP server {host}:{port}")
            self._imap_client = aioimaplib.IMAP4_SSL(host=host, port=port)
            
            await self._imap_client.wait_hello_from_server()
            
            # Login
            self.logger.debug(f"Logging in as {username}")
            response = await self._imap_client.login(username, password)
            if response.result != 'OK':
                raise NodeExecutionError(
                    self.node_id,
                    f"IMAP login failed: {response.lines}"
                )
            
            # Select folder
            self.logger.debug(f"Selecting folder {folder}")
            response = await self._imap_client.select(folder)
            if response.result != 'OK':
                raise NodeExecutionError(
                    self.node_id,
                    f"Failed to select folder {folder}: {response.lines}"
                )
            
            # Search for unseen emails
            self.logger.debug("Searching for unseen emails")
            response = await self._imap_client.search('UNSEEN')
            if response.result != 'OK':
                raise NodeExecutionError(
                    self.node_id,
                    f"Email search failed: {response.lines}"
                )
            
            # Parse email IDs
            email_ids = []
            if response.lines and response.lines[0]:
                email_ids_str = response.lines[0].decode('utf-8') if isinstance(response.lines[0], bytes) else response.lines[0]
                if email_ids_str.strip():
                    email_ids = email_ids_str.split()
            
            if not email_ids:
                self.logger.info("No unseen emails found")
                return []
            
            # Limit to max_emails
            email_ids = email_ids[:max_emails]
            
            # Fetch emails
            emails = []
            for email_id in email_ids:
                email_data = await self._fetch_email(email_id)
                if email_data:
                    emails.append(email_data)
            
            return emails
            
        except NodeExecutionError:
            raise
        except Exception as error:
            self.logger.error(f"Error retrieving emails: {error}", exc_info=True)
            raise NodeExecutionError(
                self.node_id,
                f"Failed to retrieve emails: {error}",
                cause=error
            )
    
    async def _fetch_email(self, email_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch and parse a single email.
        
        Args:
            email_id: Email ID to fetch
        
        Returns:
            Dictionary containing parsed email data, or None if fetch fails
        """
        try:
            # Fetch email content
            response = await self._imap_client.fetch(email_id, '(RFC822)')
            if response.result != 'OK':
                self.logger.warning(f"Failed to fetch email {email_id}")
                return None
            
            # Parse email content
            # Response format: [b'1 (RFC822 {size}', b'email content...', b')']
            email_content = None
            for line in response.lines:
                if isinstance(line, bytes) and b'RFC822' not in line and line != b')':
                    email_content = line
                    break
            
            if not email_content:
                self.logger.warning(f"No content found for email {email_id}")
                return None
            
            # Parse email message
            msg = email.message_from_bytes(email_content)
            
            # Extract email data
            email_data = {
                "id": email_id,
                "subject": self._decode_header(msg.get("Subject", "")),
                "from": self._decode_header(msg.get("From", "")),
                "to": self._decode_header(msg.get("To", "")),
                "date": msg.get("Date", ""),
                "body": self._extract_body(msg),
                "headers": dict(msg.items())
            }
            
            return email_data
            
        except Exception as error:
            self.logger.error(f"Error fetching email {email_id}: {error}", exc_info=True)
            return None
    
    def _decode_header(self, header_value: str) -> str:
        """
        Decode email header value.
        
        Args:
            header_value: Raw header value
        
        Returns:
            Decoded string
        """
        if not header_value:
            return ""
        
        try:
            decoded_parts = email.header.decode_header(header_value)
            decoded_str = ""
            for part, encoding in decoded_parts:
                if isinstance(part, bytes):
                    decoded_str += part.decode(encoding or 'utf-8', errors='replace')
                else:
                    decoded_str += part
            return decoded_str
        except Exception as error:
            self.logger.warning(f"Error decoding header: {error}")
            return str(header_value)
    
    def _extract_body(self, msg: Message) -> str:
        """
        Extract email body text.
        
        Args:
            msg: Email message object
        
        Returns:
            Email body as string
        """
        body = ""
        
        try:
            if msg.is_multipart():
                # Handle multipart messages
                for part in msg.walk():
                    content_type = part.get_content_type()
                    content_disposition = str(part.get("Content-Disposition", ""))
                    
                    # Skip attachments
                    if "attachment" in content_disposition:
                        continue
                    
                    # Extract text parts
                    if content_type == "text/plain":
                        payload = part.get_payload(decode=True)
                        if payload:
                            charset = part.get_content_charset() or 'utf-8'
                            body += payload.decode(charset, errors='replace')
                    elif content_type == "text/html" and not body:
                        # Use HTML as fallback if no plain text
                        payload = part.get_payload(decode=True)
                        if payload:
                            charset = part.get_content_charset() or 'utf-8'
                            body += payload.decode(charset, errors='replace')
            else:
                # Handle simple messages
                payload = msg.get_payload(decode=True)
                if payload:
                    charset = msg.get_content_charset() or 'utf-8'
                    body = payload.decode(charset, errors='replace')
        
        except Exception as error:
            self.logger.warning(f"Error extracting email body: {error}")
            body = str(msg.get_payload())
        
        return body.strip()
    
    async def _filter_emails_with_llm(
        self,
        tool_context: ToolContext,
        emails: List[Dict[str, Any]],
        filter_instruction: str
    ) -> List[Dict[str, Any]]:
        """
        Filter emails using LLM-based criteria.
        
        Requirement 6.3: Apply LLM filter instruction to determine matching emails
        
        Args:
            tool_context: ADK ToolContext
            emails: List of email dictionaries
            filter_instruction: LLM instruction describing filter criteria
        
        Returns:
            List of emails that match the filter criteria
        """
        matching_emails = []
        
        # Get the LLM instance
        llm = self.llm_instance
        if llm is None and hasattr(tool_context, 'agent') and hasattr(tool_context.agent, 'llm'):
            llm = tool_context.agent.llm
        
        if llm is None:
            self.logger.warning(
                "No LLM instance available for email filtering, returning all emails"
            )
            return emails
        
        for email_data in emails:
            try:
                # Construct prompt for LLM
                prompt = self._build_filter_prompt(email_data, filter_instruction)
                
                # Invoke LLM
                self.logger.debug(f"Filtering email {email_data['id']} with LLM")
                
                # Call LLM (simplified - actual implementation depends on ADK API)
                if hasattr(llm, 'generate_text'):
                    response = await llm.generate_text(prompt)
                elif hasattr(llm, 'generate'):
                    response = await llm.generate(prompt)
                else:
                    response = await llm(prompt)
                
                # Parse response - look for yes/no or true/false
                response_text = str(response).lower().strip()
                self.logger.debug(f"LLM response for email {email_data['id']}: '{response_text}'")
                
                # Check if email matches - be precise with word boundaries
                # Check for explicit "no" first (as a word, not substring)
                if response_text in ['no', 'false'] or response_text.startswith('no ') or response_text.endswith(' no'):
                    self.logger.debug(f"Email {email_data['id']} did not match filter")
                elif 'not match' in response_text or 'irrelevant' in response_text or 'does not match' in response_text:
                    self.logger.debug(f"Email {email_data['id']} did not match filter")
                elif response_text in ['yes', 'true'] or response_text.startswith('yes ') or response_text.endswith(' yes'):
                    matching_emails.append(email_data)
                    self.logger.debug(f"Email {email_data['id']} matched filter")
                elif 'match' in response_text or 'relevant' in response_text:
                    matching_emails.append(email_data)
                    self.logger.debug(f"Email {email_data['id']} matched filter")
                else:
                    # If unclear, don't match
                    self.logger.debug(f"Email {email_data['id']} - unclear response, not matching")
                
            except Exception as error:
                self.logger.error(
                    f"Error filtering email {email_data['id']}: {error}",
                    exc_info=True
                )
                # On error, include the email (fail open)
                matching_emails.append(email_data)
        
        return matching_emails
    
    def _build_filter_prompt(
        self,
        email_data: Dict[str, Any],
        filter_instruction: str
    ) -> str:
        """
        Build LLM prompt for email filtering.
        
        Args:
            email_data: Email data dictionary
            filter_instruction: Filter instruction from node properties
        
        Returns:
            Prompt string for LLM
        """
        prompt = f"""You are filtering emails based on specific criteria.

Filter Instruction: {filter_instruction}

Email Details:
- From: {email_data.get('from', 'Unknown')}
- Subject: {email_data.get('subject', 'No subject')}
- Date: {email_data.get('date', 'Unknown')}
- Body: {email_data.get('body', '')[:500]}...

Does this email match the filter criteria? Respond with only "YES" or "NO".
"""
        return prompt
    
    async def _mark_emails_as_read(self, emails: List[Dict[str, Any]]) -> None:
        """
        Mark emails as read on the server.
        
        Args:
            emails: List of email dictionaries with 'id' field
        """
        if not self._imap_client:
            return
        
        try:
            for email_data in emails:
                email_id = email_data.get('id')
                if email_id:
                    await self._imap_client.store(email_id, '+FLAGS', '\\Seen')
                    self.logger.debug(f"Marked email {email_id} as read")
        except Exception as error:
            self.logger.error(f"Error marking emails as read: {error}", exc_info=True)
    
    async def _disconnect(self) -> None:
        """
        Disconnect from IMAP server.
        """
        if self._imap_client:
            try:
                await self._imap_client.logout()
                self.logger.debug("Disconnected from IMAP server")
            except Exception as error:
                self.logger.warning(f"Error disconnecting from IMAP: {error}")
            finally:
                self._imap_client = None


# Export the executor
__all__ = ["EmailPollExecutor"]
