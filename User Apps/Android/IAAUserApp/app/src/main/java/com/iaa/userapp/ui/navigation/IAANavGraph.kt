package com.iaa.userapp.ui.navigation

import androidx.compose.runtime.Composable
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import com.iaa.userapp.ui.main.MainScreen
import com.iaa.userapp.ui.settings.SettingsScreen
import com.iaa.userapp.ui.splash.SplashScreen

/**
 * Single Activity navigation graph.
 * Routes: Splash → Main (WebView), Settings
 */
object Routes {
    const val SPLASH = "splash"
    const val MAIN = "main"
    const val SETTINGS = "settings"
}

@Composable
fun IAANavGraph(navController: NavHostController) {
    NavHost(
        navController = navController,
        startDestination = Routes.SPLASH
    ) {
        composable(Routes.SPLASH) {
            SplashScreen(
                onSplashFinished = {
                    navController.navigate(Routes.MAIN) {
                        popUpTo(Routes.SPLASH) { inclusive = true }
                    }
                }
            )
        }

        composable(Routes.MAIN) {
            MainScreen(
                onNavigateToSettings = {
                    navController.navigate(Routes.SETTINGS)
                }
            )
        }

        composable(Routes.SETTINGS) {
            SettingsScreen(
                onNavigateBack = {
                    navController.popBackStack()
                }
            )
        }
    }
}
