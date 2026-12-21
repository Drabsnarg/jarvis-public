"""First manager candidate scope. No setting, environment variable or HTTP request enables previews.

Unfinished integration implementations remain testable in disposable fixtures, but are not
activated by production entry points. Changing this scope requires a reviewed code release.
"""
INTEGRATION_PREVIEWS = False
PRIVATE_ACCESS = True  # qualified capability; persistent enabled setting still defaults OFF
DEFERRED_ROUTES = frozenset(('/api/connections',
                             '/api/pilot', '/api/projects/dispatch'))
DEFERRED_MESSAGE = 'Disabled in this manager release candidate; integration acceptance is pending.'
