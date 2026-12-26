package io.github.tfrancis2024lang.binday;

import android.content.Context;
import android.content.SharedPreferences;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import org.json.JSONObject;

/** Remembers which home this phone is for, and the last dates it loaded. */
final class Store {
    private Store() {}

    private static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("bins", Context.MODE_PRIVATE);
    }

    static String home(Context c) {
        return prefs(c).getString("home", null);
    }

    static boolean validName(String name) {
        return name != null && name.matches("[a-z0-9][a-z0-9-]{1,40}");
    }

    static String url(String home) {
        return Config.SITE + home + "/";
    }

    static JSONObject data(Context c) {
        try {
            return new JSONObject(prefs(c).getString("data", ""));
        } catch (Exception e) {
            return null;
        }
    }

    static void save(Context c, String home, JSONObject data) {
        prefs(c).edit().putString("home", home).putString("data", data.toString()).apply();
    }

    /** Never call on the main thread. */
    static JSONObject download(String home) throws Exception {
        HttpURLConnection http = (HttpURLConnection) new URL(url(home) + "bins.json").openConnection();
        http.setConnectTimeout(10000);
        http.setReadTimeout(10000);
        http.setUseCaches(false);
        try (InputStream in = http.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            for (int n; (n = in.read(buffer)) > 0; ) {
                out.write(buffer, 0, n);
                if (out.size() > 200000) throw new Exception("too big");
            }
            JSONObject data = new JSONObject(out.toString("UTF-8"));
            data.getJSONArray("collections");
            return data;
        } finally {
            http.disconnect();
        }
    }
}
