# Change: Fix Workspace Data Loss on Restart

## Why
Every time `start.sh` or `restart.sh` is executed, the script runs `research_assistant.sql` which contains `DROP TABLE` statements for all tables including `workspaces`, `users`, `papers`, etc. This causes complete data loss on every restart, making workspaces appear to "disappear".

## What Changes
- Modified `start.sh` (lines 184-197) to check if database tables already exist before running SQL initialization
- Added table existence check using MySQL information_schema
- Only runs `research_assistant.sql` on first startup when tables don't exist
- Subsequent restarts skip SQL initialization, preserving all existing data

## Impact
- Affected specs: `workspace-management`, `data-persistence`
- Affected code: `start.sh`
- Breaking change: No - this fixes a critical bug that caused data loss
- Database: Workspaces and all other data now persist across restarts
- User experience: Workspaces no longer disappear after running `./start.sh` or `./restart.sh`
