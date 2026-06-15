package shim.net.http;

public class BodyPublishers {
    public static HttpRequest.BodyPublisher ofString(String body) {
        return new HttpRequest.BodyPublisher(body.getBytes());
    }
    public static HttpRequest.BodyPublisher ofByteArray(byte[] body) {
        return new HttpRequest.BodyPublisher(body.clone());
    }
    public static HttpRequest.BodyPublisher noBody() {
        return new HttpRequest.BodyPublisher(new byte[0]);
    }
    private BodyPublishers() {}
}
