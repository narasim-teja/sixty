"""Every limit the API applies, in one place. The thresholds for "found" are in verdict-policy.json."""

# Clips. An N-second clip gives N - 9 readings, so 110 s is the shortest that can reach the verdict
# policy's sell.min_usable_seconds (100).
MIN_CLIP_S = 110
MAX_CLIP_S = 600
MAX_UPLOAD_BYTES = 200 * 1024 * 1024
UPLOAD_DEADLINE_S = 15 * 60
DECODE_TIMEOUT_S = 60          # for ffprobe and for ffmpeg; a real clip takes a second or two

# The log. The Pi's readings are trusted from here on: before 2026-12-05 14:40 UTC its samples were
# not timed by USB frame and its minutes are mistimed.
LOG_START_UNIX = 1_796_481_600
LOG_STALE_S = 10 * 60          # a newest minute older than this means the keeper or its sync is behind
LOG_WAIT_MAX_S = 20 * 60       # how long a clip waits for the log to reach its upload
# The widest search, counted back from the upload or the end of the requested window. p_false has been
# checked on the real log up to 5.7 days and on simulated logs at 14 (METHOD.md, Measured); by 30 it reads
# optimistic for short clips. Raise this only with a calibration run that covers the new width.
MAX_SEARCH_S = 14 * 86400

# One address, and everyone together.
UPLOADS_PER_HOUR = 10
CLIPS_AT_ONCE = 2              # uploads in progress
UPLOADS_IN_FLIGHT = 24
BACKLOG = 40                   # clips queued or being checked
# The files of every clip not finished yet, waiting ones too. Uploads in progress come on top: together at
# most 6 + 24 x 0.2 = about 11 GB of the server's 20 GB disk.
MAX_STORED_BYTES = 6 * 2 ** 30
WORKERS = 2
MAX_ATTEMPTS = 2               # a clip whose check dies with the process this often is given up on
