# MathToolbox AI

A native Python desktop studio for numerical methods. The interface uses Tkinter.

## Open the app

On Windows, double-click `run_app.cmd`, or run `python gui_app.py` in the project folder. The desktop window opens directly. Python 3.9 or later with Tkinter is required. The app uses the Python standard library.

The app loads Gemini credentials automatically. It checks `GEMINI_API_KEY`, then a private `.gemini-key` file beside `gui_app.py`. A newly extracted copy on the original laptop can also read the key from the configured MathToolbox project folder under Documents. The portable ZIP contains the app files and sample exercises. On a separate computer, the app owner can provision a credential or arrange a shared service. Text solving and Windows offline recognition are available without Gemini.

## Recognition

Image accepts PNG and JPG. Voice accepts PCM WAV and can record up to 30 seconds on Windows. Choose a microphone, select **Record voice**, and watch the input meter while you speak. Select **Stop recording**, then **Play audio** to check the clip or **Transcribe with Gemini** to interpret it. The app asks for permission to send each file to Google. Google may use free-tier submissions to improve its products. [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing/)

**Windows offline** uses the Windows English OCR and Desktop Speech components. Local image OCR works best on high-contrast printed text with a separate line for each parameter. Windows Desktop Speech availability varies with language components. Voice samples load a bundled WAV or use an installed Windows voice to generate audio. The transcript appears after recognition. If Windows cannot create a sample, record your voice or upload a WAV.

The recognized transcript fills the exercise fields. If you edit the transcript, select **Apply to exercise** to update the fields mentioned in the correction. You can append a specific correction such as `tolerance = 0.0001`, or edit a field directly. Review the parameters and select **Solve exercise**. All numerical calculations run locally in Python.

## Demo walkthrough

Select a numerical method and click **Generate sample** in the top right of the exercise panel. The sample opens in the active Text, Image, or Voice tab.

The colored header shows a moving preview of the selected method’s sample. Use **Pause preview** to stop it or drag across the preview to inspect a point or matrix step. After solving, use **Play** in **Visualization** to replay the plot or row operations, or use the slider to jump to a specific step.

- **Text:** The sample fills in the exercise text and parameters. Click **Generate sample** again to switch between the two examples for that method. Bisection’s cubic example returns 1.521484375.
- **Image:** The sample opens a printable exercise card for the selected method. Choose a recognition engine to read it. The Simpson’s example returns 2.666666667. Use **Open image** to view or print the card.
- **Voice:** Choose **Root finding**, select **Bisection**, open **Voice**, then click **Generate sample** to load the bundled 7-second synthetic speech clip. Use **Play audio** to hear it, then choose **Transcribe with Gemini** or **Windows offline**. Review the equation, bounds and tolerance, correct the transcript if needed, and confirm the fields before solving. The expected result at tolerance 0.001 is 1.521484375. Each method also includes a reference transcript. The bundled WAV was synthesized with eSpeak through [Voice Studio](https://www.toolzy.me/tool/voice-studio).
- **Linear systems:** Solve the Gaussian example and use the slider to inspect pivoting, elimination and back substitution.

The local text parser recognizes named methods, explicit expressions such as `f(x) = x^2`, common spoken operators, numerical bounds and line-oriented data. Use decimal literals or simple English number words. Edit the fields to correct unsupported notation or fill missing values.

## Project files

- `gui_app.py`, `desktop_widgets.py`, `method_catalog.py` — native desktop interface and method fields.
- `numerics.py`, `gaussian_elimination.py`, `legacy_methods.py` — numerical algorithms and traces.
- `expressions.py` — restricted math expression interpreter.
- `ai_input.py`, `recognize.ps1`, `gemini_input.py`, `desktop_audio.py` — recognition and audio capture.
- `tests/`, `notebooks/`, `samples/` — reproducible examples and checks.
- `CS301_Project_Report.pdf`, `CS301_Demo_Deck.pdf` — report and classroom demo.

Run `python -m unittest discover -s tests -v` to verify the numerical and recognition modules.
