package com.local.stzb

import android.content.Intent
import android.os.Bundle
import com.example.myapplication.BuildConfig
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.Alignment
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.CancellationException
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.myapplication.DashboardActivity
import com.example.myapplication.MainActivity
import com.example.myapplication.CaptureVpnService
import com.local.stzb.auth.AuthGateState
import com.local.stzb.core.designsystem.AstzbTheme
import com.local.stzb.core.navigation.StzbApp
import com.local.stzb.feature.auth.AuthGateScreen
import com.local.stzb.feature.overlay.BattlefieldOverlayService
import hev.sockstun.TProxyService

class StzbAppActivity : ComponentActivity() {
    private val authViewModel by viewModels<com.local.stzb.auth.AuthViewModel> {
        object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                (application as StzbApplication).createAuthViewModel() as T
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        if (BuildConfig.PERSONAL_USE) {
            setContent { AstzbTheme { PersonalStartup() } }
            return
        }
        setContent {
            val uiState by authViewModel.uiState.collectAsStateWithLifecycle()
            LaunchedEffect(Unit) {
                authViewModel.start()
            }
            AstzbTheme {
                if (uiState.state is AuthGateState.Ready) {
                    MainContent()
                } else {
                    AuthGateScreen(
                        uiState = uiState,
                        onUsernameChange = authViewModel::updateUsername,
                        onPasswordChange = authViewModel::updatePassword,
                        onModeChange = authViewModel::setRegistrationMode,
                        onSubmit = authViewModel::submit,
                        onRetry = authViewModel::retry,
                    )
                }
            }
        }
    }

    @Composable
    private fun PersonalStartup() {
        var ready by remember { mutableStateOf(false) }
        var failure by remember { mutableStateOf<String?>(null) }
        var attempt by remember { mutableStateOf(0) }
        LaunchedEffect(attempt) {
            failure = null
            try {
                (application as StzbApplication).initializePersonalData()
                ready = true
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                Log.e("StzbStartup", "个人版本地初始化失败", error)
                failure = "${error.javaClass.simpleName}: ${error.message ?: "未知错误"}"
            }
        }
        if (ready) {
            MainContent()
        } else {
            Surface(Modifier.fillMaxSize()) {
                Column(Modifier.fillMaxSize().padding(24.dp),
                    verticalArrangement = Arrangement.Center,
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("率土助手个人版", style = MaterialTheme.typography.headlineSmall)
                    Spacer(Modifier.height(16.dp))
                    val message = failure
                    if (message == null) {
                        CircularProgressIndicator()
                        Text("正在初始化本机数据…")
                    } else {
                        Text("启动失败，请保留下面的诊断信息")
                        Text(message)
                        Button(onClick = { attempt += 1 }) { Text("重试") }
                    }
                }
            }
        }
    }

    @Composable
    private fun MainContent() {
        val app = application as StzbApplication
        StzbApp(
            repository = app.battlefieldRepository,
            teamsRepository = app.teamsRepository,
            battleRepository = app.battleRepository,
            allianceRepository = app.allianceRepository,
            intelRepository = app.intelRepository,
            rankingRepository = app.rankingRepository,
            captureController = app.captureConsoleController,
            openLegacyDashboard = ::openLegacyDashboard,
            openCaptureConsole = ::openCaptureConsole,
            profileSnapshot = app.profileSnapshot(),
            onRegisterProfile = app::registerLocalProfile,
            onSwitchProfile = { profileId ->
                app.switchLocalProfile(profileId).onSuccess { recreate() }
            },
            onLogout = if (BuildConfig.PERSONAL_USE) ({}) else ::logout,
        )
    }

    private fun openLegacyDashboard(module: String) {
        startActivity(
            Intent(this, DashboardActivity::class.java).apply {
                putExtra(DashboardActivity.EXTRA_MODULE, module)
            },
        )
    }

    private fun openCaptureConsole() {
        startActivity(Intent(this, MainActivity::class.java))
    }

    private fun logout() {
        stopService(Intent(this, CaptureVpnService::class.java))
        BattlefieldOverlayService.stop(this)
        startService(
            Intent(this, TProxyService::class.java).apply {
                action = TProxyService.ACTION_DISCONNECT
            },
        )
        authViewModel.logout()
    }
}
