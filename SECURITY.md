# Security policy

Please report suspected vulnerabilities privately to the maintainers before opening a public issue. Do not include credentials, access tokens, private correspondence, or unredacted local paths in a report.

The PDF writer never executes embedded PDF actions and writes to a path chosen by the caller. Review generated files before distribution. The skill validator treats machine-local paths as findings so portable content can be checked in continuous integration.
