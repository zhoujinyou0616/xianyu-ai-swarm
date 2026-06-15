package shim.net.http;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.net.URI;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import okhttp3.Response;

class ShimHttpResponse implements HttpResponse<Object>, HttpResponse.ResponseInfo {

    private final int statusCode;
    private final Object body;
    private final HttpHeaders headers;
    private final URI uri;
    private final HttpRequest request;

    private ShimHttpResponse(int statusCode, Object body, HttpHeaders headers, URI uri, HttpRequest request) {
        this.statusCode = statusCode;
        this.body = body;
        this.headers = headers;
        this.uri = uri;
        this.request = request;
    }

    @SuppressWarnings("unchecked")
    static <T> ShimHttpResponse from(Response okResp, HttpResponse.BodyHandler<T> handler) throws Exception {
        URI uri = okResp.request().url().uri();
        Map<String, List<String>> hMap = new HashMap<>();
        for (String name : okResp.headers().names()) {
            hMap.put(name, new ArrayList<>(okResp.headers().values(name)));
        }
        HttpHeaders headers = HttpHeaders.of(hMap);
        int status = okResp.code();
        byte[] bytes = okResp.body() != null ? okResp.body().bytes() : new byte[0];
        ShimHttpResponse info = new ShimHttpResponse(status, null, headers, uri, null);
        InputStream is = new ByteArrayInputStream(bytes);
        Object body = ((HttpResponse.BodyHandler<Object>) handler).apply(info, is);
        return new ShimHttpResponse(status, body, headers, uri, null);
    }

    @Override public int statusCode() { return statusCode; }
    @Override public Object body() { return body; }
    @Override public HttpHeaders headers() { return headers; }
    @Override public URI uri() { return uri; }
    @Override public HttpRequest request() { return request; }
}
