package shim.net.http;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

public class BodyHandlers {
    public static HttpResponse.BodyHandler<String> ofString() {
        return (info, is) -> {
            try { return new String(is.readAllBytes(), StandardCharsets.UTF_8); }
            catch (Exception e) { throw new RuntimeException(e); }
        };
    }
    public static HttpResponse.BodyHandler<InputStream> ofInputStream() {
        return (info, is) -> is;
    }
    private BodyHandlers() {}
}
