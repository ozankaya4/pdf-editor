"""Forward counted uploads over a private socket to the document-only container."""
import http.client
import socket

from flask import Response, request, stream_with_context
from werkzeug.datastructures import MultiDict
from werkzeug.test import stream_encode_multipart


class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=315)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def forward(path):
    values = MultiDict(request.form)
    for name, upload in request.files.items(multi=True):
        values.add(name, upload)
    body, length, boundary = stream_encode_multipart(values)
    connection = UnixHTTP(path)
    try:
        connection.request("POST", request.path, body, {"Content-Type":"multipart/form-data; boundary="+boundary,
                                                       "Content-Length":str(length)})
        upstream = connection.getresponse()
    except Exception:
        connection.close()
        raise
    finally:
        body.close()
    def chunks():
        try:
            while block := upstream.read(131072):
                yield block
        finally:
            upstream.close()
            connection.close()
    headers = [(key, val) for key, val in upstream.getheaders()
               if key.lower() in {"content-type","content-length","content-disposition"}]
    return Response(stream_with_context(chunks()), status=upstream.status, headers=headers)
