package shim.net.http;

import java.io.IOException;
import java.net.Authenticator;
import java.net.CookieHandler;
import java.net.ProxySelector;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import java.net.URI;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public abstract class HttpClient implements AutoCloseable {

    public enum Version { HTTP_1_1, HTTP_2 }

    public enum Redirect { NEVER, ALWAYS, NORMAL }

    public interface Builder {
        Builder version(Version version);
        Builder sslContext(SSLContext sslContext);
        Builder sslParameters(SSLParameters sslParameters);
        Builder followRedirects(Redirect redirect);
        Builder executor(Executor executor);
        Builder cookieHandler(CookieHandler cookieHandler);
        Builder authenticator(Authenticator authenticator);
        Builder proxy(ProxySelector proxySelector);
        Builder priority(int priority);
        HttpClient build();
    }

    public static Builder newBuilder() {
        return new ShimBuilder();
    }

    public static HttpClient newHttpClient() {
        return newBuilder().build();
    }

    public abstract <T> HttpResponse<T> send(HttpRequest request, HttpResponse.BodyHandler<T> responseBodyHandler) throws IOException, InterruptedException;

    public abstract <T> CompletableFuture<HttpResponse<T>> sendAsync(HttpRequest request, HttpResponse.BodyHandler<T> responseBodyHandler);

    public abstract void close();

    public abstract Version version();
}
