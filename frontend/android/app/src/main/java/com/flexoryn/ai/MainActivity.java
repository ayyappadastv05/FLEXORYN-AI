package com.flexoryn.ai;

import android.os.Bundle;
import androidx.core.splashscreen.SplashScreen;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // Single splash: the system splash (logo on black) hands straight over to the app.
        SplashScreen.installSplashScreen(this);
        super.onCreate(savedInstanceState);
    }
}
