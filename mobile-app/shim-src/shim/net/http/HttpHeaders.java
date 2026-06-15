package shim.net.http;

import java.util.*;

public final class HttpHeaders {

    private final Map<String, List<String>> map;

    private HttpHeaders(Map<String, List<String>> map) {
        Map<String, List<String>> m = new LinkedHashMap<>();
        map.forEach((k, v) -> m.put(k, Collections.unmodifiableList(new ArrayList<>(v))));
        this.map = Collections.unmodifiableMap(m);
    }

    public Map<String, List<String>> map() { return map; }

    public List<String> allValues(String name) {
        return map.getOrDefault(name, List.of());
    }

    public Optional<String> firstValue(String name) {
        List<String> values = map.get(name);
        return values != null && !values.isEmpty() ? Optional.of(values.get(0)) : Optional.empty();
    }

    static HttpHeaders of(Map<String, List<String>> map) {
        return new HttpHeaders(map);
    }
}
