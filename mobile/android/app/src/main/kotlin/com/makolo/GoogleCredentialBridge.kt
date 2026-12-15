package com.makolo

import android.app.Activity
import android.os.CancellationSignal
import androidx.credentials.CredentialManager
import androidx.credentials.CredentialManagerCallback
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetCredentialResponse
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodChannel

class GoogleCredentialBridge(private val activity: Activity) {
    private var busy = false

    fun register(messenger: BinaryMessenger) {
        MethodChannel(messenger, "makolo/google_identity").setMethodCallHandler { call, result ->
            if (call.method != "signIn") {
                result.notImplemented()
                return@setMethodCallHandler
            }
            val clientId = call.argument<String>("client_id")
            val nonce = call.argument<String>("nonce")
            if (busy || clientId.isNullOrBlank() || nonce.isNullOrBlank()) {
                result.error("unavailable", null, null)
                return@setMethodCallHandler
            }
            busy = true
            try {
                val option = GetSignInWithGoogleOption.Builder(clientId).setNonce(nonce).build()
                val request = GetCredentialRequest.Builder().addCredentialOption(option).build()
                CredentialManager.create(activity).getCredentialAsync(
                    activity, request, CancellationSignal(),
                    { runnable -> activity.runOnUiThread(runnable) },
                    object : CredentialManagerCallback<GetCredentialResponse, GetCredentialException> {
                        override fun onResult(response: GetCredentialResponse) {
                            busy = false
                            try {
                                val credential = response.credential
                                if (credential !is CustomCredential ||
                                    credential.type != GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL
                                ) {
                                    result.error("unavailable", null, null)
                                    return
                                }
                                result.success(GoogleIdTokenCredential.createFrom(credential.data).idToken)
                            } catch (_: Exception) {
                                result.error("unavailable", null, null)
                            }
                        }

                        override fun onError(error: GetCredentialException) {
                            busy = false
                            if (error is GetCredentialCancellationException) result.success(null)
                            else result.error("unavailable", null, null)
                        }
                    },
                )
            } catch (_: Exception) {
                busy = false
                result.error("unavailable", null, null)
            }
        }
    }
}
