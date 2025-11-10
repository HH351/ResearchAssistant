## MODIFIED Requirements

### Requirement: Workspace Persistence Across Restarts
**Reason**: The original implementation had a critical bug where `start.sh` executed SQL DROP statements on every restart, causing complete data loss.

The system SHALL preserve all workspace data across application restarts when using `./start.sh` or `./restart.sh` scripts.

#### Scenario: First startup creates tables
- **GIVEN** a fresh database with no tables
- **WHEN** `./start.sh` is executed for the first time
- **THEN** `research_assistant.sql` is executed to create all tables
- **AND** default user (0000000) is inserted

#### Scenario: Subsequent restarts preserve data
- **GIVEN` an existing database with workspaces and user data
- **WHEN` `./start.sh` or `./restart.sh` is executed
- **THEN` the script detects that tables already exist
- **AND` skips SQL initialization
- **AND` all existing workspaces, papers, users, and other data persist

#### Scenario: Workspace created before restart persists after restart
- **GIVEN` a workspace "Test Workspace" exists in the database
- **WHEN` `./restart.sh` is executed
- **THEN` after restart, the workspace "Test Workspace" is still present
- **AND` can be accessed via the API and frontend
