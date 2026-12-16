import traceback, sys
try:
    from kokoro import KPipeline
    import numpy as np
    kp = KPipeline(lang_code="a")
    parts = [a for _, _, a in kp("Hello traveler, this is a voice check.", voice="af_heart", speed=1.08)]
    print("TTS_OK samples", sum(len(p) for p in parts))
except Exception:
    traceback.print_exc()
    sys.exit(1)
