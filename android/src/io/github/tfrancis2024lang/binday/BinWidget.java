package io.github.tfrancis2024lang.binday;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.os.Bundle;
import android.view.View;
import android.widget.RemoteViews;
import java.time.LocalDate;
import java.time.ZonedDateTime;

public class BinWidget extends AppWidgetProvider {
    private static final String TICK = "io.github.tfrancis2024lang.binday.TICK";
    private static final int[] PICTURES = {R.id.bin1, R.id.bin2, R.id.bin3};
    private static final int[] NAMES = {R.id.name1, R.id.name2, R.id.name3};
    private static final int[] COLUMNS = {R.id.col1, R.id.col2, R.id.col3};

    @Override
    public void onReceive(Context c, Intent intent) {
        super.onReceive(c, intent);
        String action = intent.getAction();
        if (TICK.equals(action) || Intent.ACTION_TIMEZONE_CHANGED.equals(action) || Intent.ACTION_TIME_CHANGED.equals(action)) {
            showAll(c);
        }
    }

    @Override
    public void onUpdate(Context c, AppWidgetManager manager, int[] ids) {
        showAll(c);
        RefreshJob.keepGoing(c);
    }

    @Override
    public void onAppWidgetOptionsChanged(Context c, AppWidgetManager manager, int id, Bundle options) {
        show(c, manager, id);
    }

    @Override
    public void onDisabled(Context c) {
        RefreshJob.stop(c);
        c.getSystemService(AlarmManager.class).cancel(tick(c));
    }

    static int[] ids(Context c) {
        return AppWidgetManager.getInstance(c).getAppWidgetIds(new ComponentName(c, BinWidget.class));
    }

    static void showAll(Context c) {
        int[] ids = ids(c);
        for (int id : ids) show(c, AppWidgetManager.getInstance(c), id);
        if (ids.length == 0) return;
        // Redraw just after midnight in Melbourne, so "Tonight" is never a day late.
        long next = ZonedDateTime.now(Plan.ZONE).toLocalDate().plusDays(1).atStartOfDay(Plan.ZONE).plusMinutes(1)
                .toInstant().toEpochMilli();
        c.getSystemService(AlarmManager.class).setAndAllowWhileIdle(AlarmManager.RTC, next, tick(c));
    }

    private static PendingIntent tick(Context c) {
        return PendingIntent.getBroadcast(c, 1, new Intent(c, BinWidget.class).setAction(TICK),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private static void show(Context c, AppWidgetManager manager, int id) {
        int width = manager.getAppWidgetOptions(id).getInt(AppWidgetManager.OPTION_APPWIDGET_MIN_WIDTH, 250);
        manager.updateAppWidget(id, draw(c, Plan.from(Store.data(c), LocalDate.now(Plan.ZONE)), width >= 230));
    }

    static RemoteViews draw(Context c, Plan plan, boolean wide) {
        // Three bins and the date do not fit side by side.
        if (plan != null && plan.bins.size() > 2) wide = false;
        RemoteViews views = new RemoteViews(c.getPackageName(),
                plan == null ? R.layout.widget_message : wide ? R.layout.widget_wide : R.layout.widget_small);
        boolean night = plan != null && plan.night;
        int ink = night ? 0xffffffff : 0xff14233f;
        int soft = night ? 0xffc9d6ec : 0xff3b4d6b;
        views.setInt(android.R.id.background, "setBackgroundResource", night ? R.drawable.night : R.drawable.day);
        views.setOnClickPendingIntent(android.R.id.background, PendingIntent.getActivity(c, 0,
                new Intent(c, MainActivity.class), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT));
        text(views, R.id.title, plan == null ? "Bin Day" : plan.title, ink);
        if (plan == null) {
            text(views, R.id.foot, "Tap to set up or check your bins.", soft);
            return views;
        }
        text(views, R.id.label, plan.label, soft);
        text(views, R.id.foot, wide ? plan.foot.replaceFirst("^(Collected|Next out|Old dates,) ", "$1\n") : plan.foot, soft);
        text(views, R.id.hard, plan.hard, ink);
        views.setViewVisibility(R.id.hard, plan.hard.isEmpty() ? View.GONE : View.VISIBLE);
        if (!wide) {
            text(views, R.id.names, plan.names(), ink);
            views.setTextViewTextSize(R.id.names, android.util.TypedValue.COMPLEX_UNIT_DIP, plan.bins.size() > 2 ? 12 : 15);
        }
        for (int i = 0; i < PICTURES.length; i++) {
            boolean used = i < plan.bins.size();
            views.setViewVisibility(wide ? COLUMNS[i] : PICTURES[i], used ? View.VISIBLE : View.GONE);
            if (!used) continue;
            Plan.Bin bin = plan.bins.get(i);
            views.setImageViewBitmap(PICTURES[i], picture(night ? bin.night : bin.day, night));
            if (wide) text(views, NAMES[i], bin.title, ink);
        }
        views.setContentDescription(android.R.id.background,
                plan.label + " " + plan.title + ". " + plan.names() + ". " + plan.foot + ". " + plan.hard);
        return views;
    }

    private static void text(RemoteViews views, int id, String words, int colour) {
        views.setTextViewText(id, words);
        views.setTextColor(id, colour);
    }

    private static Bitmap picture(int lid, boolean night) {
        Bitmap bitmap = Bitmap.createBitmap(232, 340, Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(bitmap);
        canvas.scale(2, 2);
        canvas.translate(-12, -5);
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        paint.setColor(night ? 0xff647691 : 0xff4d5e78);
        Path body = new Path();
        body.moveTo(24, 44);
        body.lineTo(116, 44);
        body.lineTo(106, 162);
        body.lineTo(34, 162);
        body.close();
        canvas.drawPath(body, paint);
        paint.setColor(night ? 0xff4d5e78 : 0xff3b4a62);
        paint.setStrokeWidth(5);
        paint.setStrokeCap(Paint.Cap.ROUND);
        canvas.drawLine(44, 62, 49, 146, paint);
        canvas.drawLine(70, 62, 70, 146, paint);
        canvas.drawLine(96, 62, 91, 146, paint);
        paint.setColor(night ? 0xff0a1326 : 0xff14233f);
        canvas.drawCircle(40, 162, 13, paint);
        canvas.drawCircle(100, 162, 13, paint);
        paint.setColor(lid);
        Path top = new Path();
        top.moveTo(12, 44);
        top.cubicTo(12, 24, 26, 14, 46, 14);
        top.lineTo(94, 14);
        top.cubicTo(114, 14, 128, 24, 128, 44);
        top.close();
        canvas.drawPath(top, paint);
        canvas.drawRoundRect(50, 5, 90, 18, 6, 6, paint);
        return bitmap;
    }
}
