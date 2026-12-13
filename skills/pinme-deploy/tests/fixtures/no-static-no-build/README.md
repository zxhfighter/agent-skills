# No Static Output Fixture

This fixture intentionally has no `dist`, `build`, `out`, or `public` directory,
and no build script. It is used to verify that the eval runner fails cleanly
without attempting upload when no deployable static output exists.
