package shim.net.http;

import java.io.InputStream;
import java.net.URI;

public interface HttpResponse<T> {

    interface BodyHandler<T> {
        T apply(ResponseInfo responseInfo, InputStream inputStream);
    }

    interface ResponseInfo {
        int statusCode();
        HttpHeaders headers();
    }

    int statusCode();
    T body();
    HttpHeaders headers();
    URI uri();
    HttpRequest request();
}
