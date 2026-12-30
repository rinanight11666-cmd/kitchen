package ru.kitchen.tv;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

/** Принимает настройки, введённые на компьютере (pc/kitchen-keys.bat). Панель заберёт их при следующем открытии. */
public class SetupReceiver extends BroadcastReceiver {
    static final String PREFS = "pending";
    static final String[] KEYS = { "sync_token", "igor_host", "igor_key" };

    @Override public void onReceive(Context c, Intent i) {
        SharedPreferences.Editor e = c.getSharedPreferences(PREFS, 0).edit();
        for (String k : KEYS) {
            String v = i.getStringExtra(k);
            if (v != null && !v.trim().isEmpty()) { e.putString(k, v.trim()); }
        }
        e.commit();
        setResultData("ok");
    }
}
