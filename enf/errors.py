"""Outcomes that are facts about the input, not failures of enf."""


class ClipRejected(Exception):
    """The clip cannot be measured. reason: undecodable (ffmpeg cannot
    read it, or not within the caller's time limit), no_audio (no audio stream, or silence), too_short (fewer estimator readings than any
    measurement needs), too_long (past the limit the caller set)."""

    def __init__(self, reason, detail):
        if reason not in ("undecodable", "no_audio", "too_short", "too_long"):
            raise ValueError(f"not a reason to reject a clip: {reason}")
        self.reason, self.detail = reason, detail
        super().__init__(f"{reason}: {detail}")
