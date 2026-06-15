package shim.net.http;

import java.net.Authenticator;
import java.net.CookieHandler;
import java.net.ProxySelector;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import java.util.concurrent.Executor;

class ShimBuilder implements HttpClient.Builder {
    HttpClient.Version version = HttpClient.Version.HTTP_1_1;
    SSLContext sslContext;
    SSLParameters sslParameters;
    HttpClient.Redirect redirect = HttpClient.Redirect.NEVER;
    Executor executor;
    CookieHandler cookieHandler;

    @Override public HttpClient.Builder version(HttpClient.Version v) { this.version = v; return this; }
    @Override public HttpClient.Builder sslContext(SSLContext s) { this.sslContext = s; return this; }
    @Override public HttpClient.Builder sslParameters(SSLParameters s) { this.sslParameters = s; return this; }
    @Override public HttpClient.Builder followRedirects(HttpClient.Redirect r) { this.redirect = r; return this; }
    @Override public HttpClient.Builder executor(Executor e) { this.executor = e; return this; }
    @Override public HttpClient.Builder cookieHandler(CookieHandler c) { this.cookieHandler = c; return this; }
    @Override public HttpClient.Builder authenticator(Authenticator a) { return this; }
    @Override public HttpClient.Builder proxy(ProxySelector p) { return this; }
    @Override public HttpClient.Builder priority(int p) { return this; }
    @Override public HttpClient build() { return new ShimHttpClient(this); }
}
