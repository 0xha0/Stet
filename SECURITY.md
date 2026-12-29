# Security

Please report a security problem privately, through **Security → Report a vulnerability** on the GitHub page of this
repository, and not in a public issue.

What Stet is meant to hold:

- `stet serve` answers this machine only. It has no sign-in, so exposing its port to a network is not supported. A way
  for a web page of another site to read or change a review is a vulnerability.
- Building a document changes no file outside the project's cache, and runs no program that came with the document unless
  the user trusted it with `stet trust`. The same holds for a review project that arrives together with a document.

Known, and not held: TeX can read every file that the user of the service can read, and print it into the PDF. The setting
that used to limit this has no effect since TeX Live 2026. A container limits it to the folders that are mounted.
