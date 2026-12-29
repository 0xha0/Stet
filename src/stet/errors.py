"""Why an operation does not do what it was asked. The message of these is for the person or the agent who asked; any
other exception is a fault of the program, and its text stays in the log."""


class Refused(Exception):
    """The request cannot be carried out as it stands."""


class NoProject(Refused):
    """No review project has this name."""


class BuildError(Refused):
    """The document could not be typeset."""
