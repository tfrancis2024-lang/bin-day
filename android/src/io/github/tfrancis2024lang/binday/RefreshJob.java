package io.github.tfrancis2024lang.binday;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;

/** Fetches new dates a few times a day, only when there is internet. */
public class RefreshJob extends JobService {
    private static final int REGULAR = 1;
    private static final int NOW = 2;

    static void keepGoing(Context c) {
        JobScheduler jobs = c.getSystemService(JobScheduler.class);
        if (jobs.getPendingJob(REGULAR) == null) {
            jobs.schedule(new JobInfo.Builder(REGULAR, new ComponentName(c, RefreshJob.class))
                    .setPeriodic(6 * 3600 * 1000L).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build());
        }
        jobs.schedule(new JobInfo.Builder(NOW, new ComponentName(c, RefreshJob.class))
                .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).build());
    }

    static void stop(Context c) {
        c.getSystemService(JobScheduler.class).cancelAll();
    }

    @Override
    public boolean onStartJob(JobParameters params) {
        Context app = getApplicationContext();
        String home = Store.home(app);
        if (home == null) return false;
        new Thread(() -> {
            boolean retry = false;
            try {
                org.json.JSONObject data = Store.download(home);
                // The home may have been changed while this was loading.
                if (home.equals(Store.home(app))) Store.save(app, home, data);
            } catch (Exception e) {
                retry = params.getJobId() == NOW;
            }
            BinWidget.showAll(app);
            jobFinished(params, retry);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters params) {
        return true;
    }
}
