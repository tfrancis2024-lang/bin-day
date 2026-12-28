package io.github.tfrancis2024lang.binday;

import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** Works out what the widget should say today. */
final class Plan {
    static final ZoneId ZONE = ZoneId.of("Australia/Melbourne");
    private static final DateTimeFormatter SHORT = DateTimeFormatter.ofPattern("EEE d MMM", Locale.ENGLISH);

    boolean night;
    String label;
    String title;
    String foot;
    String hard = "";
    final List<Bin> bins = new ArrayList<>();

    enum Bin {
        GREEN("Green", 0xff45b649, 0xff2f9a35),
        YELLOW("Yellow", 0xffffd21f, 0xffffd21f),
        RED("Red", 0xffe8453c, 0xffd22f2f),
        PURPLE("Purple", 0xffa678d8, 0xff7b45b5);

        final String title;
        final int night;
        final int day;

        Bin(String title, int night, int day) {
            this.title = title;
            this.night = night;
            this.day = day;
        }
    }

    /** Returns null when there are no dates to show. */
    static Plan from(JSONObject data, LocalDate today) {
        if (data == null) return null;
        Plan plan = null;
        LocalDate date = null;
        LocalDate after = null;
        JSONArray days = data.optJSONArray("collections");
        for (int i = 0; days != null && i < days.length() && after == null; i++) {
            try {
                JSONObject day = days.getJSONObject(i);
                LocalDate when = LocalDate.parse(day.getString("date"));
                if (when.isBefore(today)) continue;
                List<Bin> found = new ArrayList<>();
                JSONArray names = day.getJSONArray("bins");
                for (int j = 0; j < names.length() && found.size() < 3; j++) {
                    for (Bin bin : Bin.values()) {
                        if (bin.name().equalsIgnoreCase(names.getString(j))) found.add(bin);
                    }
                }
                if (found.isEmpty()) continue;
                if (plan == null) {
                    plan = new Plan();
                    plan.bins.addAll(found);
                    date = when;
                } else {
                    after = when;
                }
            } catch (Exception ignored) {
                // Skip a day that cannot be read.
            }
        }
        if (plan == null) return null;

        boolean old = true;
        try {
            old = ChronoUnit.DAYS.between(LocalDate.parse(data.getString("checked")), today) > 4;
        } catch (Exception ignored) {
            // No check date: treat as old.
        }
        plan.night = date.equals(today.plusDays(1));
        if (date.equals(today)) {
            plan.label = "Today";
            plan.title = "Collected";
            plan.foot = after == null ? "Bring bins in" : "Next out " + SHORT.format(after.minusDays(1));
        } else {
            plan.label = "Put out";
            plan.title = plan.night ? "Tonight" : SHORT.format(date.minusDays(1));
            plan.foot = "Collected " + SHORT.format(date);
        }
        try {
            LocalDate hard = LocalDate.parse(data.getJSONObject("hard").getString("date"));
            if (!hard.isBefore(today)) plan.hard = "Hard rubbish " + DateTimeFormatter.ofPattern("d MMM", Locale.ENGLISH).format(hard);
        } catch (Exception ignored) {
            // No hard rubbish date.
        }
        if (old) plan.foot = "Old dates, please check";
        return plan;
    }

    String names() {
        StringBuilder text = new StringBuilder();
        for (Bin bin : bins) text.append(text.length() > 0 ? " + " : "").append(bin.title);
        return text.toString();
    }
}
