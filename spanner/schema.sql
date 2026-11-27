-- CloudDesk M1 schema. GoogleSQL dialect. Applied to the local Spanner emulator.
-- Database: servicedesk. Source of truth for tables, interleaving, and indexes.

CREATE TABLE Customers (
  CustomerId STRING(36) NOT NULL,
  DisplayName STRING(200) NOT NULL,
  Email STRING(320) NOT NULL,
  Company STRING(200) NOT NULL,
  Phone STRING(32),
  Tier STRING(32) NOT NULL,
  Status STRING(32) NOT NULL,
  CreatedAt TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp=true),
  UpdatedAt TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp=true)
) PRIMARY KEY (CustomerId);

CREATE TABLE Agents (
  AgentId STRING(36) NOT NULL,
  DisplayName STRING(200) NOT NULL,
  Email STRING(320) NOT NULL,
  Role STRING(32) NOT NULL,
  Team STRING(64) NOT NULL,
  Status STRING(32) NOT NULL,
  MaxConcurrent INT64 NOT NULL,
  CreatedAt TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp=true),
  UpdatedAt TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp=true)
) PRIMARY KEY (AgentId);

CREATE TABLE Tickets (
  CustomerId STRING(36) NOT NULL,
  TicketId STRING(36) NOT NULL,
  AgentId STRING(36),
  Subject STRING(500) NOT NULL,
  Description STRING(MAX) NOT NULL,
  Status STRING(32) NOT NULL,
  Priority STRING(16) NOT NULL,
  PriorityRank INT64 NOT NULL,
  Channel STRING(32) NOT NULL,
  Category STRING(64) NOT NULL,
  Queue STRING(64) NOT NULL,
  CreatedAt TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp=true),
  UpdatedAt TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp=true),
  ResolvedAt TIMESTAMP,
  ClosedAt TIMESTAMP,
  CONSTRAINT FK_Tickets_Agent FOREIGN KEY (AgentId) REFERENCES Agents (AgentId) ON DELETE NO ACTION
) PRIMARY KEY (CustomerId, TicketId),
  INTERLEAVE IN PARENT Customers ON DELETE CASCADE;

CREATE TABLE TicketComments (
  CustomerId STRING(36) NOT NULL,
  TicketId STRING(36) NOT NULL,
  CommentId STRING(36) NOT NULL,
  AuthorType STRING(16) NOT NULL,
  AuthorId STRING(36),
  Body STRING(MAX) NOT NULL,
  IsInternal BOOL NOT NULL,
  CreatedAt TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp=true)
) PRIMARY KEY (CustomerId, TicketId, CommentId),
  INTERLEAVE IN PARENT Tickets ON DELETE CASCADE;

CREATE TABLE AssistantActions (
  CustomerId STRING(36) NOT NULL,
  TicketId STRING(36) NOT NULL,
  ActionId STRING(36) NOT NULL,
  ActionType STRING(64) NOT NULL,
  Model STRING(64) NOT NULL,
  Status STRING(32) NOT NULL,
  Confidence FLOAT64,
  Summary STRING(MAX) NOT NULL,
  CreatedAt TIMESTAMP NOT NULL OPTIONS (allow_commit_timestamp=true)
) PRIMARY KEY (CustomerId, TicketId, ActionId),
  INTERLEAVE IN PARENT Tickets ON DELETE CASCADE;

CREATE INDEX QueueStatus
ON Tickets (Queue, Status, PriorityRank, CreatedAt)
STORING (Subject, AgentId, Channel, Category, Priority);

CREATE UNIQUE INDEX TicketLookup
ON Tickets (TicketId)
STORING (Status, Priority, Subject, Queue, AgentId, Channel, CreatedAt, UpdatedAt);

CREATE NULL_FILTERED INDEX AgentWorkload
ON Tickets (AgentId, Status, PriorityRank)
STORING (Subject, Queue, Priority, Channel, UpdatedAt);

CREATE INDEX CustomerTickets
ON Tickets (CustomerId, Status, CreatedAt DESC)
STORING (Subject, Priority, PriorityRank, Queue, AgentId),
INTERLEAVE IN Customers;
