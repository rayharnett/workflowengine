// MongoDB initialization script
// This script creates the database and collection, and inserts sample workflows

db = db.getSiblingDB('hrassist');

// Create workflows collection
db.createCollection('workflows');

// Create indexes for better query performance
db.workflows.createIndex({ "status": 1 });
db.workflows.createIndex({ "teamId": 1 });
db.workflows.createIndex({ "name": 1 });

print('Database and collection created successfully');

// Insert a sample workflow (optional - uncomment to add)
/*
db.workflows.insertOne({
  "name": "Sample Email Workflow",
  "description": "A simple workflow to demonstrate the engine",
  "teamId": ObjectId("000000000000000000000000"),
  "status": "active",
  "version": 1,
  "nodes": [
    {
      "id": "email-poll-1",
      "type": "default",
      "position": { "x": 100, "y": 100 },
      "data": {
        "label": "Poll Email",
        "componentType": "integration-email-poll",
        "properties": {
          "mailboxType": "imap",
          "host": "imap.gmail.com",
          "port": 993,
          "username": "test@example.com",
          "password": "${EMAIL_PASSWORD}",
          "folder": "INBOX",
          "pollInterval": 300,
          "markAsRead": false,
          "llmFilter": "Return true for all emails",
          "maxEmails": 5
        }
      }
    }
  ],
  "edges": [],
  "createdAt": new Date(),
  "lastModifiedAt": new Date()
});

print('Sample workflow inserted');
*/
