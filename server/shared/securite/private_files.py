"""Private files (identity documents, papers of a partner, proofs of an offer): always read through the API."""
from typing import IO

from django.http import FileResponse


def private_file_response(handle: IO[bytes], content_type: str, name: str) -> FileResponse:
    """The file as an answer that no cache keeps and that cannot run any script, even opened directly in the browser.

    `name` has no extension. A PDF is downloaded: browsers do not show one under the `sandbox` rule."""
    pdf = content_type == 'application/pdf'
    response = FileResponse(handle, content_type=content_type or 'application/octet-stream',
                            as_attachment=pdf, filename=f"{name}.{'pdf' if pdf else 'jpg'}")
    response['Cache-Control'] = 'no-store'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Content-Security-Policy'] = "default-src 'none'; img-src 'self'; sandbox"
    return response
