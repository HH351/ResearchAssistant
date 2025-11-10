## ADDED Requirements

### Requirement: Automatic User Creation
**Reason**: Current implementation throws 404 error instead of creating users automatically, breaking documented behavior.

The authentication system SHALL automatically create a new User record when a userId is provided that does not match any existing user in the database. The system MUST use the cookie's userId value as the user_id field and commit the new user to the database with proper UUID generation.

#### Scenario: First-time user access
- **GIVEN** a userId cookie value "test-user-123" that does not exist in the database
- **WHEN** the user makes an authenticated request
- **THEN** a new User record SHALL be created with user_id="test-user-123"
- **AND** subsequent requests with the same userId SHALL return the existing user

#### Scenario: Existing user access
- **GIVEN** a userId cookie value that matches an existing User.user_id in the database
- **WHEN** the user makes an authenticated request
- **THEN** the existing User record SHALL be returned without creating a new one
