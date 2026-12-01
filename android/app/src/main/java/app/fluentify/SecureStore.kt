package app.fluentify

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * A very small secure store for the session refresh token.
 *
 * An AES-256-GCM key is generated inside Android Keystore and never leaves it;
 * only ciphertext (IV + tag + payload) reaches SharedPreferences. A backup of
 * the preferences file is useless without the device's key, and uninstalling
 * the app destroys both. Only two fixed keys are accepted, so a compromised
 * page cannot use this as general-purpose storage.
 *
 * Passwords are never written here. The access token stays in page memory.
 */
class SecureStore(context: Context) {
    private val prefs = context.getSharedPreferences("fluentify.secure", Context.MODE_PRIVATE)

    companion object {
        private const val ALIAS = "fluentify.secure.v1"
        private const val TRANSFORM = "AES/GCM/NoPadding"
        private const val IV_BYTES = 12
        private val ALLOWED = setOf("refresh")
    }

    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getEntry(ALIAS, null) as? KeyStore.SecretKeyEntry)?.let { return it.secretKey }
        val generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generator.init(
            KeyGenParameterSpec.Builder(
                ALIAS,
                KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
            )
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return generator.generateKey()
    }

    @Synchronized
    fun put(name: String, value: String): Boolean {
        if (name !in ALLOWED) return false
        return try {
            val cipher = Cipher.getInstance(TRANSFORM)
            cipher.init(Cipher.ENCRYPT_MODE, key())
            val body = cipher.iv + cipher.doFinal(value.toByteArray(Charsets.UTF_8))
            prefs.edit().putString(name, Base64.encodeToString(body, Base64.NO_WRAP)).apply()
            true
        } catch (e: Exception) {
            false
        }
    }

    @Synchronized
    fun get(name: String): String? {
        if (name !in ALLOWED) return null
        return try {
            val raw = prefs.getString(name, null) ?: return null
            val body = Base64.decode(raw, Base64.NO_WRAP)
            if (body.size <= IV_BYTES) return null
            val cipher = Cipher.getInstance(TRANSFORM)
            cipher.init(
                Cipher.DECRYPT_MODE, key(),
                GCMParameterSpec(128, body.copyOfRange(0, IV_BYTES))
            )
            String(cipher.doFinal(body.copyOfRange(IV_BYTES, body.size)), Charsets.UTF_8)
        } catch (e: Exception) {
            // A key destroyed with the device, or a corrupted record: treat it
            // as signed out rather than crashing on launch.
            null
        }
    }

    @Synchronized
    fun clear(name: String) {
        if (name in ALLOWED) prefs.edit().remove(name).apply()
    }
}
