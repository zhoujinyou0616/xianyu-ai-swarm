package shim.net.http;

import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.LinkedHashMap;
import java.util.ArrayList;

public class HttpRequest {

    private final URI uri;
    private final String method;
    private final HttpHeaders headers;
    private final BodyPublisher bodyPublisher;

    private HttpRequest(Builder builder) {
        this.uri = builder.uri;
        this.method = builder.method;
        this.headers = HttpHeaders.of(builder.headers);
        this.bodyPublisher = builder.bodyPublisher;
    }

    public URI uri() { return uri; }
    public String method() { return method; }
    public HttpHeaders headers() { return headers; }
    public BodyPublisher bodyPublisher() { return bodyPublisher; }

    Map<String, List<String>> headersMap() { return headers.map(); }

    public static Builder newBuilder() { return new Builder(); }
    public static Builder newBuilder(URI uri) { return new Builder().uri(uri); }

    public static class Builder {
        private URI uri;
        private String method = "GET";
        private BodyPublisher bodyPublisher;
        private Map<String, List<String>> headers = new LinkedHashMap<>();

        public Builder uri(URI uri) { this.uri = uri; return this; }
        public Builder header(String name, String value) {
            headers.computeIfAbsent(name, k -> new ArrayList<>()).add(value);
            return this;
        }
        public Builder headers(String... namesAndValues) {
            for (int i = 0; i < namesAndValues.length; i += 2) {
                headers.computeIfAbsent(namesAndValues[i], k -> new ArrayList<>()).add(namesAndValues[i + 1]);
            }
            return this;
        }
        public Builder GET() { this.method = "GET"; this.bodyPublisher = null; return this; }
        public Builder POST(BodyPublisher bodyPublisher) { this.method = "POST"; this.bodyPublisher = bodyPublisher; return this; }
        public Builder PUT(BodyPublisher bodyPublisher) { this.method = "PUT"; this.bodyPublisher = bodyPublisher; return this; }
        public Builder DELETE(BodyPublisher bodyPublisher) { this.method = "DELETE"; this.bodyPublisher = bodyPublisher; return this; }
        public Builder method(String method, BodyPublisher bodyPublisher) {
            this.method = method;
            this.bodyPublisher = bodyPublisher;
            return this;
        }
        public HttpRequest build() { return new HttpRequest(this); }
    }

    public static class BodyPublisher {
        private final byte[] content;
        BodyPublisher(byte[] content) { this.content = content; }
        byte[] getContent() { return content; }
    }
}
