"""Administration: the people who use the platform, and a short overview.

Shared between the two subsystems: accounts belong to the learner subsystem,
lessons to the content subsystem, and this package only reads and switches
what both already have. No table is added: ``admin`` is one of the four roles
allowed by ``user_account.role`` since migration 001, and ``is_active`` already
switches an account off.
"""
