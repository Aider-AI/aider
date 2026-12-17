import time


class ModelTiming:
    """Client-observed request and content-chunk timing, not backend token timing."""

    def __init__(self, model_name, stream):
        self.model_name = model_name
        self.stream = stream
        self.started = time.perf_counter()
        self.first_content = None
        self.content_chunks = 0

    def record_content_chunk(self):
        if self.first_content is None:
            self.first_content = time.perf_counter() - self.started
        self.content_chunks += 1

    def report(self, status):
        duration = time.perf_counter() - self.started
        report = f"Model timing ({self.model_name}): {status} in {duration:.2f}s."
        if self.stream:
            if self.first_content is None:
                report += " First content chunk: unavailable."
            else:
                report += f" First content chunk: {self.first_content:.2f}s."
            report += f" Content chunks: {self.content_chunks} (not tokens)."
        return report
