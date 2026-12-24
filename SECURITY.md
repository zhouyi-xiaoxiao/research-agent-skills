# Security policy

Please report suspected vulnerabilities privately to the maintainers before opening a public issue. Do not include credentials, access tokens, private correspondence, or unredacted local paths in a report.

The PDF tool does not run embedded actions, does not copy them to its output, and writes only to the path chosen by the caller, through a temporary file in the same folder. Review generated files before distribution. The skill validator treats machine-local paths as findings so portable content can be checked in continuous integration.
