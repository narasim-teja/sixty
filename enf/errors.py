"""Outcomes that are facts about the input, not failures of enf."""


class ClipRejected(Exception):
    """The clip cannot be measured. reason is the contract's ClipRejectedReason:
    undecodable (ffmpeg cannot read it), no_audio (no audio stream, or silence), too_short (fewer
    estimator readings than any measurement needs)."""

    def __init__(self, reason, detail):
        if reason not in ("undecodable", "no_audio", "too_short"):
            raise ValueError(f"not a ClipRejectedReason: {reason}")
        self.reason, self.detail = reason, detail
        super().__init__(f"{reason}: {detail}")
