package com.shikaraw.clevercalculator.widget

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.widget.RemoteViews
import com.shikaraw.clevercalculator.MainActivity
import com.shikaraw.clevercalculator.R
import com.shikaraw.clevercalculator.data.WidgetStateStore
import com.shikaraw.clevercalculator.model.CalcMode

class CalculatorWidgetProvider : AppWidgetProvider() {
    override fun onUpdate(
        context: Context,
        appWidgetManager: AppWidgetManager,
        appWidgetIds: IntArray
    ) {
        appWidgetIds.forEach { id ->
            appWidgetManager.updateAppWidget(id, buildViews(context))
        }
    }

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == ACTION_REFRESH) {
            updateAll(context)
        }
        super.onReceive(context, intent)
    }

    private fun buildViews(context: Context): RemoteViews {
        val views = RemoteViews(context.packageName, R.layout.widget_calculator)
        val snapshot = WidgetStateStore.read(context)
        views.setTextViewText(
            R.id.widget_mode,
            snapshot?.modeLabel ?: "微积分"
        )
        views.setTextViewText(
            R.id.widget_expr,
            snapshot?.expression?.ifBlank { context.getString(R.string.widget_empty_expr) }
                ?: context.getString(R.string.widget_empty_expr)
        )
        views.setTextViewText(
            R.id.widget_result,
            snapshot?.result?.ifBlank { context.getString(R.string.widget_empty_result) }
                ?: context.getString(R.string.widget_empty_result)
        )

        views.setOnClickPendingIntent(R.id.widget_root, openPending(context, null, 1))
        views.setOnClickPendingIntent(R.id.widget_open, openPending(context, null, 2))
        views.setOnClickPendingIntent(
            R.id.widget_calculus, openPending(context, CalcMode.CALCULUS, 10)
        )
        views.setOnClickPendingIntent(
            R.id.widget_matrix, openPending(context, CalcMode.MATRIX, 11)
        )
        views.setOnClickPendingIntent(
            R.id.widget_ode, openPending(context, CalcMode.ODE, 12)
        )

        val refresh = Intent(context, CalculatorWidgetProvider::class.java)
            .setAction(ACTION_REFRESH)
        views.setOnClickPendingIntent(
            R.id.widget_refresh,
            PendingIntent.getBroadcast(
                context,
                20,
                refresh,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
            )
        )
        return views
    }

    private fun openPending(
        context: Context,
        mode: CalcMode?,
        requestCode: Int
    ): PendingIntent {
        val intent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or
                Intent.FLAG_ACTIVITY_CLEAR_TOP or
                Intent.FLAG_ACTIVITY_SINGLE_TOP
            if (mode != null) putExtra(EXTRA_MODE, mode.key)
        }
        return PendingIntent.getActivity(
            context,
            requestCode,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
    }

    companion object {
        const val ACTION_REFRESH = "com.shikaraw.clevercalculator.WIDGET_REFRESH"
        const val EXTRA_MODE = "mode"

        fun updateAll(context: Context) {
            val manager = AppWidgetManager.getInstance(context)
            val component = ComponentName(context, CalculatorWidgetProvider::class.java)
            val ids = manager.getAppWidgetIds(component)
            if (ids.isEmpty()) return
            val provider = CalculatorWidgetProvider()
            val views = provider.buildViews(context)
            ids.forEach { manager.updateAppWidget(it, views) }
        }
    }
}
