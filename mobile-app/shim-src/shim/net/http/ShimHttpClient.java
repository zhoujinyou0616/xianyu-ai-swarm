package shim.net.http;

import java.io.IOException;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.RequestBody;
import okhttp3.MediaType;
import okhttp3.Response;

class ShimHttpClient extends HttpClient {

    private final OkHttpClient okClient;
    private final ExecutorService executor = Executors.newCachedThreadPool();

    ShimHttpClient(ShimBuilder builder) {
        OkHttpClient.Builder okBuilder = new OkHttpClient.Builder();
        if (builder.sslContext != null) {
            try {
                javax.net.ssl.TrustManagerFactory tmf = javax.net.ssl.TrustManagerFactory.getInstance(
                    javax.net.ssl.TrustManagerFactory.getDefaultAlgorithm());
                tmf.init((java.security.KeyStore) null);
                javax.net.ssl.TrustManager[] tms = tmf.getTrustManagers();
                if (tms.length > 0 && tms[0] instanceof javax.net.ssl.X509TrustManager) {
                    okBuilder.sslSocketFactory(builder.sslContext.getSocketFactory(),
                        (javax.net.ssl.X509TrustManager) tms[0]);
                }
            } catch (Exception e) {
                // Last resort: use the sslContext's socket factory without custom trust manager
                okBuilder.sslSocketFactory(builder.sslContext.getSocketFactory());
            }
        }
        this.okClient = okBuilder.build();
    }

    @Override
    @SuppressWarnings("unchecked")
    public <T> HttpResponse<T> send(HttpRequest request, HttpResponse.BodyHandler<T> responseBodyHandler) throws IOException {
        Request okReq = toOkRequest(request);
        try (Response okResp = okClient.newCall(okReq).execute()) {
            return (HttpResponse<T>) ShimHttpResponse.from(okResp, responseBodyHandler);
        } catch (IOException e) {
            throw e;
        } catch (Exception e) {
            throw new IOException(e);
        }
    }

    @Override
    public <T> CompletableFuture<HttpResponse<T>> sendAsync(HttpRequest request, HttpResponse.BodyHandler<T> responseBodyHandler) {
        return CompletableFuture.supplyAsync(() -> {
            try {
                return send(request, responseBodyHandler);
            } catch (Exception e) {
                throw new RuntimeException(e);
            }
        }, executor);
    }

    @Override
    public void close() {
        okClient.dispatcher().executorService().shutdown();
        okClient.connectionPool().evictAll();
        executor.shutdown();
    }

    @Override
    public Version version() {
        return Version.HTTP_1_1;
    }

    private Request toOkRequest(HttpRequest req) {
        Request.Builder okBuilder = new Request.Builder().url(req.uri().toString());
        for (Map.Entry<String, java.util.List<String>> entry : req.headersMap().entrySet()) {
            for (String v : entry.getValue()) {
                okBuilder.addHeader(entry.getKey(), v);
            }
        }
        String method = req.method();
        HttpRequest.BodyPublisher bp = req.bodyPublisher();
        if ("GET".equals(method)) {
            okBuilder.get();
        } else if ("DELETE".equals(method) && bp == null) {
            okBuilder.delete();
        } else {
            java.util.List<String> ct = req.headersMap().get("Content-Type");
            String ctStr = (ct != null && !ct.isEmpty()) ? ct.get(0) : "application/json";
            MediaType mediaType = MediaType.parse(ctStr);
            byte[] body = bp != null ? bp.getContent() : new byte[0];
            okBuilder.method(method, RequestBody.create(mediaType, body));
        }
        return okBuilder.build();
    }
}
