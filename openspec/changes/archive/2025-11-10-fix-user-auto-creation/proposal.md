# Change: Fix User Auto-Creation on First Access

## Why
The current authentication system throws a 404 error when a user doesn't exist in the database, which breaks the documented behavior of automatically creating users on first access. This causes workspaces and other user data to appear to "disappear" when the backend restarts, because the user cannot authenticate.

## What Changes
- Modify `get_current_user` function in `backend/auth.py` to automatically create a new User record when one doesn't exist for the provided userId
- Remove the 404 error when user is not found
- Use the cookie's userId value as both `user_id` and `id` fields for the new User record

## Impact
- Affected specs: `auth` (authentication system)
- Affected code: `backend/auth.py`, specifically the `get_current_user` function
- Breaking change: No - this restores intended behavior, though technically it's a behavior change
- Database: Will automatically create User records on first access instead of requiring manual setup
