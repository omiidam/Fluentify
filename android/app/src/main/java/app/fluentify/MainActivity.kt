package app.fluentify

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.content.Context
import android.content.res.Configuration
import android.graphics.Color
import android.graphics.drawable.ColorDrawable
import android.media.AudioAttributes
import android.os.Build
import android.os.Bundle
import android.print.PrintAttributes
import android.print.PrintManager
import android.speech.RecognitionListener
import android.speech.RecognitionService
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.util.Log
import android.webkit.JavascriptInterface
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.OnBackPressedCallback
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.webkit.WebViewAssetLoader
import java.util.Locale

/**
 * The whole UI and the chatbot engine are bundled in assets/www, and the
 * asset loader exposes them over https://appassets.androidplatform.net/ so
 * that fetch("data/memory.json") is same-origin and is not blocked by the
 * stricter file:// origin rules. That is the offline install: it needs no
 * network, and it is what a build with no `fluentify.appUrl` still ships.
 *
 * A build that sets `fluentify.appUrl` opens the hosted Fluentify instead
 * (BuildConfig.APP_URL, read through PAGE_URL below). The two share every
 * bridge in this file, so speech, printing and the secure refresh token work
 * the same way whichever page the WebView is showing.
 *
 * Speech out: the 🎧 Listening panel speaks through Android's built-in
 * text-to-speech engine via the AndroidTTS bridge (fully offline, no network,
 * no API key); on the web build the page falls back to the Web Speech API.
 *
 * Speech in: the 🎙 composer button goes the other way through the AndroidSTT
 * bridge, using RecognizerIntent - the recogniser that already ships with the
 * OS. That means no speech model to download, no API key, and nothing of the
 * learner's voice leaves the device unless they themselves enabled an online
 * recogniser in system settings (EXTRA_PREFER_OFFLINE is honoured when the
 * app is configured that way). Partial results stream back so the interim
 * text appears as they speak.
 */
class MainActivity : AppCompatActivity() {

    private var tts: TextToSpeech? = null
    private var ttsReady = false
    private var web: WebView? = null
    private val secure by lazy { SecureStore(applicationContext) }

    /* Callbacks handed to the STT bridge for this one recognition. */
    private var sttPartial: ((String) -> Unit)? = null
    private var sttFinal: ((String) -> Unit)? = null
    private var sttError: ((String) -> Unit)? = null

    private val micPermission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
            if (granted) {
                startRecognizer(sttLanguage)
            } else {
                sttError?.invoke("not-allowed")
                clearSttCallbacks()
            }
        }

    private val recognizerLauncher =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
            // result.data is an Intent?, and mixing it with a Bundle fallback
            // widens the expression to their common supertype - so the Intent
            // methods below stop resolving. Keep the nullable Intent and let
            // the safe call do the work.
            val results = if (result.resultCode == Activity.RESULT_OK) {
                result.data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
            } else {
                null
            }
            val text = results?.joinToString(" ")?.trim().orEmpty()

            if (result.resultCode == Activity.RESULT_OK) {
                if (text.isNotEmpty()) {
                    sttFinal?.invoke(text)
                } else {
                    // RESULT_OK with nothing in it happens when the recogniser
                    // returns without a usable hypothesis. Saying so beats
                    // pretending the microphone is simply not responding.
                    sttError?.invoke("no-speech")
                }
            } else {
                sttError?.invoke("no-speech")
            }
            clearSttCallbacks()
        }

    private var sttLanguage: String = "en-GB"

    private fun clearSttCallbacks() {
        sttPartial = null
        sttFinal = null
        sttError = null
    }

    /**
     * A real SpeechRecognizer, not RecognizerIntent.
     *
     * RecognizerIntent launches the system dialog as its own activity: the
     * app has no handle on it, cannot stop it, gets one final answer when it
     * closes, and the page's mic button has no relationship to its lifecycle.
     * That is why holding the button left dictation running with nothing to
     * stop it, and why nothing was heard until the dialog ended.
     *
     * SpeechRecognizer is driven in-process: partial results arrive as the
     * user speaks, and stop() is immediate. On-device is preferred where the
     * system offers it, so an offline install does not stream the microphone
     * to a server - which on a phone abroad is the difference between
     * dictating and failing.
     */
    private var speech: SpeechRecognizer? = null

    private fun buildRecognizer(language: String): SpeechRecognizer? {
        val onDevice = if (android.os.Build.VERSION.SDK_INT >= 31) {
            try {
                SpeechRecognizer.isOnDeviceRecognitionAvailable(this)
            } catch (e: Exception) {
                false
            }
        } else {
            false
        }
        val made = try {
            if (onDevice) SpeechRecognizer.createOnDeviceSpeechRecognizer(this)
            else SpeechRecognizer.createSpeechRecognizer(this)
        } catch (e: Exception) {
            null
        }
        if (made == null) return null
        made.setRecognitionListener(object : RecognitionListener {
            override fun onReadyForSpeech(params: Bundle?) {}
            override fun onBeginningOfSpeech() {}
            override fun onRmsChanged(rmsdB: Float) {}
            override fun onBufferReceived(buffer: ByteArray?) {}
            override fun onEndOfSpeech() {}
            override fun onEvent(eventType: Int, params: Bundle?) {}

            override fun onError(error: Int) {
                // Map the platform codes onto what the page already knows how
                // to say. A bare "aborted" for everything told the user nothing.
                val code = when (error) {
                    SpeechRecognizer.ERROR_NO_MATCH,
                    SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> "no-speech"
                    SpeechRecognizer.ERROR_NETWORK,
                    SpeechRecognizer.ERROR_NETWORK_TIMEOUT -> "network"
                    SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> "not-allowed"
                    SpeechRecognizer.ERROR_AUDIO -> "audio-capture"
                    SpeechRecognizer.ERROR_RECOGNIZER_BUSY -> "busy"
                    else -> "aborted"
                }
                releaseRecognizer()
                sttError?.invoke(code)
                clearSttCallbacks()
            }

            override fun onResults(results: Bundle?) {
                val text = results
                    ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    ?.firstOrNull().orEmpty()
                releaseRecognizer()
                if (text.isBlank()) {
                    sttError?.invoke("no-speech")
                } else {
                    sttFinal?.invoke(text)
                }
                clearSttCallbacks()
            }

            override fun onPartialResults(partialResults: Bundle?) {
                // The real-time part: this fires repeatedly while they speak.
                val text = partialResults
                    ?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)
                    ?.firstOrNull()
                if (!text.isNullOrBlank()) sttPartial?.invoke(text)
            }
        })
        sttLanguage = language
        return made
    }

    private fun startRecognizer(language: String) {
        releaseRecognizer()
        val rec = buildRecognizer(language)
        if (rec == null) {
            // No in-process recogniser: fall back to the system dialog, which
            // at least transcribes something on a device that offers nothing
            // better.
            launchRecognizerDialog(language)
            return
        }
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM
            )
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, language)
            putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, packageName)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
        }
        speech = rec
        try {
            rec.startListening(intent)
        } catch (e: Exception) {
            releaseRecognizer()
            sttError?.invoke("service-not-allowed")
            clearSttCallbacks()
        }
    }

    /** stopListening gives the engine a chance to emit what it heard. */
    private fun stopRecognizer() {
        val rec = speech ?: return
        try {
            rec.stopListening()
        } catch (e: Exception) {
            releaseRecognizer()
        }
    }

    private fun releaseRecognizer() {
        val rec = speech ?: return
        speech = null
        try {
            rec.cancel()
        } catch (e: Exception) {
            // already stopped
        }
        try {
            rec.destroy()
        } catch (e: Exception) {
            // already destroyed
        }
    }

    private fun launchRecognizerDialog(language: String) {
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(
                RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM
            )
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, language)
            putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, packageName)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
        }
        try {
            recognizerLauncher.launch(intent)
        } catch (e: Exception) {
            sttError?.invoke("service-not-allowed")
            clearSttCallbacks()
        }
    }

    /* The app has a theme of its own, and it is not the phone's: a learner on
       a night-mode phone can read the light page. So the colour the window is
       painted in before the WebView has a frame cannot come from the system's
       night resources alone - that is a dark field in front of a light loading
       page. The page writes its choice here, and the next cold start opens on
       the same colour the loading page is.
       No choice stored yet: fall back to the resource, which follows the phone. */
    private fun savedTheme(): String? =
        getSharedPreferences("fluentify.ui", Context.MODE_PRIVATE).getString("theme", null)

    private fun launchPaper(theme: String? = savedTheme()): Int = when (theme) {
        "light" -> 0xFFEEF0CD.toInt()
        "dark" -> 0xFF100A2A.toInt()
        else -> ContextCompat.getColor(this, R.color.launch_paper)
    }

    /** The window, its two bars and their icons, in the app's own theme. */
    private fun paintLaunchChrome(theme: String?) {
        val paper = launchPaper(theme)
        window.setBackgroundDrawable(ColorDrawable(paper))
        @Suppress("DEPRECATION")
        window.statusBarColor = paper
        @Suppress("DEPRECATION")
        window.navigationBarColor = paper
        val systemDark = (resources.configuration.uiMode
            and Configuration.UI_MODE_NIGHT_MASK) == Configuration.UI_MODE_NIGHT_YES
        val light = when (theme) {
            "light" -> true
            "dark" -> false
            else -> !systemDark
        }
        WindowInsetsControllerCompat(window, window.decorView).apply {
            isAppearanceLightStatusBars = light
            isAppearanceLightNavigationBars = light
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        paintLaunchChrome(savedTheme())

        if (applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE != 0) {
            // Lets chrome://inspect read the console and the page source of a
            // debug build, which is the difference between guessing at a
            // blank screen and reading the error that caused it.
            WebView.setWebContentsDebuggingEnabled(true)
        }

        val view = buildWebView()
        web = view

        setContentView(view)
        /* A recreated activity restores the WebView's own state instead of
           starting over: the page is a single document, and reloading it threw
           away the section the learner was reading. `restoreState` returns the
           history it restored, or null when there is nothing to restore. */
        val restored = try {
            savedInstanceState?.let { view.restoreState(it) }
        } catch (e: Exception) {
            null
        }
        if (restored == null) view.loadUrl(PAGE_URL)

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                // Read web, not the captured local: after a renderer restart
                // the original view is destroyed and asking it whether it can
                // go back is asking a corpse.
                val live = web
                if (live != null && live.canGoBack()) live.goBack() else finish()
            }
        })
    }

    private fun buildWebView(): WebView {
        val loader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this))
            .build()

        return WebView(this).apply {
            /* The surface between the launch window and the page's first frame:
               unstyled it is black, which is the black flash that sat between
               the fox window and the loading card. It is the same resource the
               window background uses, so there is one colour from the tap to
               the card, in either theme. */
            setBackgroundColor(launchPaper())
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            settings.loadWithOverviewMode = true
            settings.useWideViewPort = true
            // The renderer is a separate process, and by default it is only as
            // important as any other background process: Android killed it
            // with reason=LOW_MEMORY repeatedly *while the app was on screen*,
            // which is the white page and the sudden jump out of the app.
            // Saying that this WebView is important does not give it memory,
            // but it tells the low-memory killer to look elsewhere first.
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                setRendererPriorityPolicy(WebView.RENDERER_PRIORITY_IMPORTANT, true)
            }
            addJavascriptInterface(TtsBridge(), "AndroidTTS")
            addJavascriptInterface(SttBridge(), "AndroidSTT")
            addJavascriptInterface(PrintBridge(), "AndroidPrint")
            addJavascriptInterface(SecureBridge(), "AndroidSecure")
            addJavascriptInterface(ThemeBridge(), "AndroidTheme")
            webViewClient = object : WebViewClient() {
                override fun shouldInterceptRequest(
                    view: WebView,
                    request: WebResourceRequest
                ): WebResourceResponse? = loader.shouldInterceptRequest(request.url)

                override fun shouldOverrideUrlLoading(
                    view: WebView,
                    request: WebResourceRequest
                ): Boolean = !isAppOrigin(request.url.toString())

                /**
                 * The renderer runs in its own process. When it is killed -
                 * out of memory is the usual reason, and this page is heavy
                 * enough to be a candidate on a constrained device - Android
                 * kills the whole application with it unless this returns
                 * true. That is what "opens and immediately jumps out of the
                 * app" was: no JS error, nothing in logcat about the page,
                 * the process simply gone.
                 *
                 * It lives on WebViewClient, not on Activity. Activity has no
                 * such method, so an override there does not compile, and the
                 * error names a real API that does exist - which is exactly
                 * the kind of mistake that reads as a broken toolchain.
                 */
                override fun onRenderProcessGone(
                    dying: WebView,
                    detail: RenderProcessGoneDetail
                ): Boolean = recoverFromRendererLoss(dying, detail.didCrash())
            }
        }
    }

    /* Renderer deaths are not always one-off. On a device that is genuinely out
     * of memory the replacement renderer is killed too, and rebuilding it on
     * every callback turns one death into a loop: reload, rebuild, die, reload,
     * with the app never getting past its first screen and the battery draining
     * while the learner watches. Three restarts inside a minute is the
     * allowance; after that the page gets a native card with a Reload button
     * instead of another attempt the device cannot afford. */
    private var rendererRestarts = 0
    private var firstRestartAt = 0L

    private fun recoverFromRendererLoss(dying: WebView, crashed: Boolean): Boolean {
        releaseRecognizer()
        clearSttCallbacks()
        web = null
        Log.w(
            "FluentifyWeb",
            if (crashed) "WebView renderer crashed" else "WebView renderer was killed by the system"
        )
        /* Detach and destroy the dead instance before anything else. Its
           renderer is gone, so every API on it is a call into a dead process;
           leaving it in the tree also keeps a full Chromium view - and the
           activity's reference to it - alive for as long as the screen is.
           Nothing may reuse it afterwards. */
        try {
            (dying.parent as? android.view.ViewGroup)?.removeView(dying)
        } catch (ignored: Exception) {
            // already detached, or the process is gone; nothing left to do
        }
        try {
            dying.destroy()
        } catch (ignored: Exception) {
        }

        // The window is going away anyway: rebuilding here would race onFinish.
        if (isFinishing || isDestroyed) return true

        try {
            Toast.makeText(
                this,
                if (crashed) "Reloading — the page renderer crashed"
                else "Reloading — Android stopped the page renderer",
                Toast.LENGTH_SHORT
            ).show()
        } catch (ignored: Exception) {
        }

        val now = System.currentTimeMillis()
        if (rendererRestarts == 0 || now - firstRestartAt > 60_000L) {
            firstRestartAt = now
            rendererRestarts = 0
        }
        if (rendererRestarts >= 3) {
            // Three automatic restarts inside a minute already failed on this
            // device. Another one would be a loop with a fixed period, so hand
            // the choice back instead.
            setContentView(rendererFallback())
            return true
        }
        rendererRestarts += 1

        val fresh = buildWebView()
        web = fresh
        setContentView(fresh)
        /* ?recover=1 tells the page to reopen the section the learner was in
           (recorded in sessionStorage by the panel code) instead of landing on
           Home as if this were a fresh launch. */
        fresh.loadUrl(PAGE_URL + "?recover=1")
        return true
    }

    /**
     * Shown when the renderer could not be kept alive. A blank white screen is
     * indistinguishable from a crash, so this says what happened and offers
     * one deliberate way back rather than retrying on the device's behalf.
     */
    private fun rendererFallback(): android.view.View {
        val box = android.widget.LinearLayout(this).apply {
            orientation = android.widget.LinearLayout.VERTICAL
            setPadding(64, 160, 64, 64)
            setBackgroundColor(0xFFFDFBF6.toInt())
        }
        box.addView(android.widget.TextView(this).apply {
            text = "Fluentify could not keep the page open.\n\n" +
                "The device stopped the page renderer three times. " +
                "Nothing you saved has been lost.\n\n" +
                "\u0641\u0644\u0648\u0646\u062a\u06cc\u0641\u0627\u06cc \u0646\u062a\u0648\u0627\u0646\u0633 \u0635\u0641\u062d\u0647 \u0631\u0627 \u0628\u0627\u0632 \u0646\u06af\u0647 \u062f\u0627\u0631\u062f. \u0647\u06cc\u0686 \u06cc\u06a9 \u0627\u0632 \u067e\u06cc\u0634\u0631\u0641\u062a\u200c\u0647\u0627\u06cc \u0634\u0645\u0627 \u0627\u0632 \u062f\u0633\u062a \u0646\u0631\u0641\u062a\u0647 \u0627\u0633\u062a."
            textSize = 17f
            setTextColor(0xFF2A2A2A.toInt())
        })
        box.addView(android.widget.Button(this).apply {
            text = "Reload \u2014 \u0628\u0627\u0632\u06af\u0630\u0627\u0631\u06cc \u062f\u0648\u0628\u0627\u0631\u0647"
            setOnClickListener {
                rendererRestarts = 0
                firstRestartAt = 0L
                val fresh = buildWebView()
                web = fresh
                setContentView(fresh)
                fresh.loadUrl(PAGE_URL + "?recover=1")
            }
        })
        return box
    }

    /**
     * The WebView's own state, so a recreated activity (or a process death)
     * comes back to the same page and history instead of a fresh load. The
     * section inside the page is kept by the page itself in sessionStorage.
     */
    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        try {
            web?.saveState(outState)
        } catch (ignored: Exception) {
            // a renderer that is already gone has nothing to save
        }
    }

    override fun onPause() {
        super.onPause()
        web?.onPause()
    }

    override fun onResume() {
        super.onResume()
        web?.onResume()
    }

    companion object {
        /** The bundled page: what a build with no live origin configured loads. */
        private const val ASSET_PAGE =
            "https://appassets.androidplatform.net/assets/www/index.html"

        /**
         * Where this build opens.
         *
         * `BuildConfig.APP_URL` comes from the `fluentify.appUrl` Gradle
         * property and is empty by default, which keeps the offline bundle.
         * When it is set the same WebView loads the hosted application: the
         * asset copy stays on disk, so an install with no connection still has
         * the page it shipped with rather than an error screen.
         */
        private val PAGE_URL: String
            get() = BuildConfig.APP_URL.ifBlank { ASSET_PAGE }
    }

    /** scheme://host of a URL, or null when it does not parse. */
    private fun originOf(url: String?): String? {
        if (url.isNullOrBlank()) return null
        return try {
            val parsed = android.net.Uri.parse(url)
            val scheme = parsed.scheme ?: return null
            val host = parsed.host ?: return null
            "$scheme://$host"
        } catch (e: Exception) {
            null
        }
    }

    /**
     * Is this URL still the application?
     *
     * Compared by origin, not by the exact page path: the hosted build serves
     * its sections as paths under one origin, and the offline bundle serves
     * everything under the asset loader's fixed origin. Anything else - a
     * link out, an OAuth page, an ad - belongs to the browser, not to a
     * WebView that holds the learner's session.
     */
    private fun isAppOrigin(url: String?): Boolean {
        val app = originOf(PAGE_URL) ?: return false
        if (url == null) return false
        return url == app || url.startsWith("$app/")
    }

    /**
     * JS → the system print dialog, which is where "Save as PDF" lives on
     * Android. The page's print stylesheet strips everything but the
     * certificate, so what comes out of this is the certificate and not a
     * screenshot of the app. WebView has no window.print(), which is why the
     * page calls this bridge first and only falls back to window.print().
     */
    /**
     * The page's theme, handed to the window so the next cold start opens in
     * it. The page keeps the choice in its own storage for its own paint; this
     * is the copy the window can read before any JavaScript has run.
     */
    inner class ThemeBridge {
        @JavascriptInterface
        fun set(name: String?) {
            val next = if (name == "dark") "dark" else "light"
            getSharedPreferences("fluentify.ui", Context.MODE_PRIVATE)
                .edit().putString("theme", next).apply()
            runOnUiThread {
                paintLaunchChrome(next)
                web?.setBackgroundColor(launchPaper(next))
            }
        }
    }

    inner class PrintBridge {
        @JavascriptInterface
        fun print() {
            runOnUiThread {
                val live = web ?: return@runOnUiThread
                val manager = getSystemService(Context.PRINT_SERVICE) as? PrintManager
                    ?: return@runOnUiThread
                try {
                    val adapter = live.createPrintDocumentAdapter("Fluentify certificate")
                    manager.print(
                        "Fluentify certificate",
                        adapter,
                        PrintAttributes.Builder()
                            .setMediaSize(PrintAttributes.MediaSize.ISO_A4.asLandscape())
                            .build()
                    )
                } catch (e: Exception) {
                    Toast.makeText(
                        this@MainActivity,
                        "Printing is not available on this device.",
                        Toast.LENGTH_SHORT
                    ).show()
                }
            }
        }
    }

    /**
     * The session refresh token only. The bridge refuses every other key and
     * refuses calls when the loaded page is not the bundled application, so a
     * navigated-away page cannot read or replace the credential. The value is
     * encrypted by SecureStore with a Keystore key.
     */
    inner class SecureBridge {
        /* The loaded page must be the application itself. With a hosted origin
           configured that is any path under it; with the bundled page it is
           the asset loader's origin and nothing else. */
        private fun trusted(): Boolean = isAppOrigin(web?.url)

        @JavascriptInterface
        fun set(name: String?, value: String?) {
            if (!trusted() || name == null || value == null || value.length > 4096) return
            secure.put(name, value)
        }

        @JavascriptInterface
        fun get(name: String?): String? {
            if (!trusted() || name == null) return null
            return secure.get(name)
        }

        @JavascriptInterface
        fun clear(name: String?) {
            if (!trusted() || name == null) return
            secure.clear(name)
        }
    }

    /** JS → native speech. Called from the page via window.AndroidTTS. */
    inner class TtsBridge {
        @JavascriptInterface
        fun speak(text: String?) {
            if (text.isNullOrBlank()) return
            runOnUiThread {
                val engine = tts
                if (engine != null && ttsReady) {
                    try {
                        // media stream = clearer, and honours the volume slider
                        engine.setAudioAttributes(
                            AudioAttributes.Builder()
                                .setUsage(AudioAttributes.USAGE_MEDIA)
                                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
                                .build()
                        )
                        // General American is the course model; fall back to
                        // plain English only on a device with no US voice.
                        engine.language =
                            if (engine.isLanguageAvailable(Locale.US) >= TextToSpeech.LANG_AVAILABLE)
                                Locale.US else Locale.ENGLISH
                        engine.setSpeechRate(0.95f)
                        engine.setPitch(1.0f)
                    } catch (ignored: Exception) {
                    }
                    engine.speak(text, TextToSpeech.QUEUE_FLUSH, null, "fluentify")
                }
            }
        }

        @JavascriptInterface
        fun stop() {
            runOnUiThread { tts?.stop() }
        }

        @JavascriptInterface
        fun isReady(): Boolean = ttsReady
    }

    /** JS → native speech recognition, the mirror image of the TTS bridge. */
    inner class SttBridge {
        /** Does this device have a usable recogniser at all? */
        @JavascriptInterface
        fun available(): Boolean {
            if (!SpeechRecognizer.isRecognitionAvailable(this@MainActivity)) return false
            // <queries> covers the recogniser intent for API 30+, so the
            // in-process path is reachable too.
            val i = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            return i.resolveActivity(packageManager) != null
        }

        @JavascriptInterface
        fun hasPermission(): Boolean =
            ContextCompat.checkSelfPermission(
                this@MainActivity, Manifest.permission.RECORD_AUDIO
            ) == PackageManager.PERMISSION_GRANTED

        /**
         * Begin recognition. The three callbacks are the JS functions
         * onPartial / onFinal / onError; each is invoked with a plain string
         * so the page never has to know about Android Bundle types.
         */
        @JavascriptInterface
        fun start(
            language: String?,
            onPartial: String?,
            onFinal: String?,
            onError: String?
        ) {
            sttLanguage = language ?: "en-GB"
            val w = web ?: return
            sttPartial = { text -> w.evaluateJavascript("window.$onPartial(${quote(text)})", null) }
            sttFinal = { text -> w.evaluateJavascript("window.$onFinal(${quote(text)})", null) }
            sttError = { code -> w.evaluateJavascript("window.$onError(${quote(code)})", null) }

            runOnUiThread {
                if (hasPermission()) {
                    startRecognizer(sttLanguage)
                } else {
                    micPermission.launch(Manifest.permission.RECORD_AUDIO)
                }
            }
        }

        @JavascriptInterface
        fun stop() {
            runOnUiThread { stopRecognizer() }
        }

        /** Tear the microphone down: called when the activity goes away. */
        fun release() {
            releaseRecognizer()
            clearSttCallbacks()
        }

        private fun quote(s: String): String {
            val sb = StringBuilder("\"")
            for (c in s) {
                when {
                    c == '"' -> sb.append("\\\"")
                    c == '\\' -> sb.append("\\\\")
                    c == '\n' -> sb.append("\\n")
                    c == '\r' -> sb.append("\\r")
                    c == '\t' -> sb.append("\\t")
                    // Char.toInt() is hidden on Kotlin 1.9; Char.code is the
                    // replacement and is a non-negative code point by contract.
                    c.code < 0x20 -> sb.append("\\u").append(
                        String.format(Locale.ROOT, "%04x", c.code)
                    )
                    else -> sb.append(c)
                }
            }
            return sb.append('"').toString()
        }
    }

    override fun onStart() {
        super.onStart()
        if (tts == null) {
            tts = TextToSpeech(this) { status ->
                ttsReady = status == TextToSpeech.SUCCESS
                if (ttsReady) {
                    tts?.language =
                        if (tts!!.isLanguageAvailable(Locale.US) >= TextToSpeech.LANG_AVAILABLE)
                            Locale.US else Locale.ENGLISH
                }
            }
        }
    }

    override fun onStop() {
        super.onStop()
        tts?.stop()
        // Backgrounded with the microphone open is how dictation used to end up
        // stuck: the page's stop() never arrived because the page was gone.
        releaseRecognizer()
    }

    override fun onDestroy() {
        super.onDestroy()
        tts?.shutdown()
        tts = null
        releaseRecognizer()
        clearSttCallbacks()
    }
}