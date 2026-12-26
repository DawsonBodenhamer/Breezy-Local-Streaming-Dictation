# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.17] - Unreleased

### Fixed
- **Accidental dictation in Google Sheets**
  - Selecting a cell with one click keeps it unchanged while you speak. Double-click the cell to place the text cursor inside it and dictate normally.
- **Dictation in Google Docs**
  - Fixed an issue that could stop Breezy from typing while you were editing a Google Doc.
- **Stray text from microphone noise**
  - Reduced stray letters from coughs, snorts, and nose blowing while Breezy is left listening.

---

## [1.0.16] - 2026-12-16

### Fixed
- **Dictating into Antigravity 2.0's chat box**
  - Fixed dictation being ignored in Antigravity 2.0's chat box. Even though it works like Codex's composer, its `@` mention and `/` command suggestions make Windows report it as a dropdown-style input rather than a standard text field; Breezy now recognizes editable inputs of that kind with full context-aware capitalization and spacing, while still blocking read-only menus and dropdowns.
- **Intermittent skipped dictation in Obsidian**
  - Fixed a focus check that could occasionally refuse to type into an active Obsidian note—such as next to bullet points—when the editor briefly reported an unclear selection or formatting state.

---

## [1.0.15] - 2026-12-01

### Fixed
- **Continuing after a spoken Backspace**
  - Fixed an intermittent capital letter in the middle of a sentence when an editor takes a moment to report that its period was deleted.

---

## [1.0.14] - 2026-11-16

### Fixed
- **Capitalization after Backspace**
  - Continuing a sentence after saying "backspace" to remove its period now stays lowercase, even when the command and continuation are spoken together.

---

## [1.0.13] - 2026-10-30

### Changed
- **Easier spoken numbers**
  - Use "number" as an easier alternative to the existing "digit" command: "number three" types "3", just like "digit three". Both commands also support larger numbers, such as "number twelve" or "digit twelve" for "12"; phrases such as "number of things" stay as words.

### Fixed
- **Times inside sentences**
  - Keep spoken times consistent within a sentence: "let's do five thirty-seven" types "let's do 5:37" instead of "let's do 537".

---

## [1.0.12] - 2026-10-26

### Fixed
- **Spoken question marks**
  - Prevent automatic punctuation from adding a second question mark beside one you dictate.
- **Sentence capitalization**
  - Capitalize the next sentence after a spoken period, question mark or exclamation mark, including across pauses. Continuing in the middle of a sentence after moving the cursor or switching apps stays lowercase.

---

## [1.0.11] - 2026-10-25

### Fixed
- **Browser dictation compatibility**
  - Fixed dictation in some rich-text editing fields such as notes in Milanote.

---

## [1.0.10] - 2026-10-25

### Fixed
- **Built-in browser dictation**
  - Fixed an issue where dictated text did not appear in an editable field in Codex's built-in browser.

---

## [1.0.9] - 2026-10-16

### Fixed
- **Spoken punctuation after Backspace**
  - Saying "backspace comma" now deletes a character and types the comma without requiring a pause between commands. Other explicitly spoken punctuation is preserved as well.

---

## [1.0.8] - 2026-09-10

### Fixed
- **Reliable tray icon after Windows logon**
  - Breezy now repairs its tray registration automatically if Windows starts the dictation and hotkey processes before the notification area is ready. Dictation startup is not delayed, and the recovery check stops as soon as the icon is present.

---

## [1.0.7] - 2026-09-06

### Added
- **The `spacebar` voice command**
  - Saying `spacebar` now presses the Spacebar key once to insert a space regardless of what the content looks like around the caret or whether automatic spacing is suppressed. Repeated commands insert additional spaces, while natural phrases containing the word (like "the spacebar" or "spacebar key") remain plain dictated text.
- **The `backspace` voice command**
  - Saying `backspace` now natively presses the Backspace key once to erase the preceding character without typing out the word "backspace". Repeated commands delete additional characters, while natural phrases containing the word (like "press backspace") remain plain dictated text.

### Fixed
- **Preserved first utterance after switching windows**
  - Switching to a new window (like Brave, an editor, or a terminal) and speaking immediately no longer loses the first utterance due to transient focus latency during the application transition. Breezy now reliably acquires stable focus before evaluating injection.
- **Resilient background startup and failure logging**
  - If a system cleaner, antivirus false alarm, or interrupted update ever damages the command-line helper, Breezy now automatically falls back to starting dictation directly rather than failing to launch on startup. Any missing startup files are also now recorded directly to the supervisor log instead of failing silently.

---

## [1.0.6] - 2026-09-05

### Fixed
- **Preserved word spacing when moving the mouse**
  - Moving your mouse, resting a hand on your desk, or scrolling during a pause while dictating in apps like IntelliJ, Antigravity, or Photoshop no longer causes your next words to stick to the previous word without a space (typing `helloworld` instead of `hello world`). Breezy now keeps your word spacing intact when the mouse simply moves or scrolls, while still cleanly starting fresh if you click somewhere new or type on your keyboard.

---

## [1.0.5] - 2026-09-03

### Fixed
- **Windowless startup on Windows**
  - Prevented Breezy's automatic logon startup from leaving a Windows Terminal window open for the entire session.
- **Reliable next-word capitalization**
  - Saying `cap` now reliably capitalizes exactly the next word, no matter where you are in the text and regardless of the Capitalization choices for new paragraphs and new lines. Those choices are only supposed to decide whether new paragraphs and new lines start with a capital letter on their own, but they could silently swallow the explicit capital, so `cap dog` sometimes typed plain `dog` mid-sentence.

### Added
- **The `capital` command**
  - `capital` now works like `cap` but is easier to hear: `capital dog` types `Dog`. One exception keeps everyday speech natural: in `the capital of France`, the word `capital` stays ordinary dictated text.

---

## [1.0.4] - 2026-09-03

### Fixed
- **Reliable tray restart on Windows**
  - Fixed **Restart dictation** leaving Breezy unable to start again after the existing dictation process stopped successfully.

---

## [1.0.3] - 2026-08-31

### Added
- **Optional automatic punctuation**
  - Added a tray choice that lets each user keep inferred sentence punctuation on or off while preserving punctuation they dictate explicitly and punctuation inside numbers, versions, and contractions. The choice is off by default, so nothing is added unless you say it — `hello comma world` types `Hello, world` whether the choice is on or off.
- **Spoken number formatting**
  - Breezy now converts spoken numbers of ten or greater to digits, so `twenty-two rabbits` becomes `22 rabbits` while single-digit counts stay words.
  - Ambiguous number speech is rechecked to tell times from cardinals: `five thirty seven` types `5:37` and `five hundred thirty seven` types `537`. Long numbers stay together even when you pause between the chunks, so `three million five hundred forty two thousand three hundred eight` arrives as one `3,542,308`, even if you have to take a breath right after "three million". But if you pause long enough, it will come out as two separate numbers like `3,000,000` `542,308`.
- **Explicit digit commands**
  - Say `digit zero` through `digit nine` to type one literal numeral without having it interpreted as a time or larger number, including fluent consecutive commands and commands directly after dictated underscores or other separators. For example, `digit seven` types `7`, and `digit one digit two digit three` types `1 2 3`.
- **Paragraph and line capitalization controls**
  - Added new tray menu settings for capitalizing text at empty documents and blank-line paragraphs or after one line break, including spoken `new paragraph` and `new line` commands across streamed phrases. Saying `new paragraph hello` types a blank line followed by `Hello` when the paragraph choice is on, and `new line hello` types the next line as `Hello` when the line choice is on.
  - Both choices default on.
- **Temporary all-caps toggle**
  - Say `caps lock` to turn temporary all caps on, repeat it within two seconds to turn it off, or let it expire automatically after two seconds of silence. Existing `all caps on` and `all caps off` commands remain available but are harder to pronounce so that's why I replaced them. For example, `fresh bread caps lock straight out of the oven` types `fresh bread STRAIGHT OUT OF THE OVEN`.
- **Grouped dictation corrections**
  - One correction can now contain several phrases Breezy may hear and one exact result to type instead, so a single correction can cover both `jon` and `john` and always type `John` instead.
- **Clearer startup and troubleshooting information**
  - The tray now tells you when dictation is still loading or could not start, instead of accepting the shortcut without explaining why nothing happened.

### Changed
- **Breezy Dictation name**
  - Renamed the app to Breezy Dictation. The original name was a mouthful lol

### Fixed
- **Repeated-phrase handling**
  - Stopped Breezy from repeatedly typing the same phrases during a single dictation session while still allowing intentional repetition, so saying `pork` once types it once, but saying it twice on purpose still types it twice.
- **Removed stray starter text**
  - Removed starter-example text that could occasionally appear in your dictation by mistake. I had tried inserting this text to help reduce commas, and it kind of worked but it also caused the model to frequently insert the example phrase into the output, which is a worse trade-off.
- **Reliable logon startup**
  - Registers automatic startup directly against the Breezy supervisor, so a missing windowless-script wrapper cannot produce a Windows Script Host error or prevent startup.

---

## [1.0.2] - 2026-08-26

### Changed
- **Lighter automatic comma style**
  - Updated the default dictation prompt to reduce unnecessary commas during fast, continuous speech while preserving appropriate commas in expressive speech. I noticed the model was inserting commas all over the place, and that’s not really my style. But if you’re somebody who likes a lot of commas, you can always dictate them manually by saying “comma.”

---

## [1.0.1] - 2026-08-25

### Added
- Automatically reset active capitalization modes (`all caps on`, `caps on`, `cap`) after 2 seconds of silence.

### Fixed
- Insert dictated text into modern Windows Notepad without delayed or corrupted Unicode characters.
- Close smart quotes correctly when `close quote` is split across streamed phrases.

---

## [1.0.0] - 2026-08-25

### Added
- Initial release

---
