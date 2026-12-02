# Assumptions

| Decision | Reason |
| --- | --- |
| A normalized name and a private 12-character return code identify a visitor. First visits receive a code once. A visitor who loses it can start a new history. | Two people can share a name. A code avoids requiring an email address, phone number, or account. Names match without regard to case or repeated whitespace. |
| Visitors confirm permission from everyone pictured for both the initial display and future replays. | The screen is visible to people nearby, so consent is required before any files are saved. |
| The display shows only the photo. The server stores the normalized name, a hashed code, and a re-encoded photo with metadata removed. A shared browser shows the code until the next visit or navigation. | Earlier photos need a private identifier for replay. The display needs only the current image. |
| Photos stay in the local SQLite database between visits. The event organizer handles the stored data and can retire the database after the event, with the server stopped. | Returning visitors need persistent history. The assignment gives no retention period. |
| A visit uploads one to five still JPG, PNG, or WebP files, each up to 5 MiB and 24 megapixels. Images are oriented, resized to fit 1920 by 1920, and stored as JPEG. The full request cap is 26 MiB. | These limits handle common phone and computer photos while bounding upload and decode work. |
| The whole batch succeeds or fails together. Batches queue in the order they commit, and returning visits play new photos first, followed by earlier photos oldest first. | A predictable queue preserves simultaneous uploads and does not interrupt a photo already playing. |
| The server gives each slide eight seconds by default. An idle display checks for a slide roughly every 750 milliseconds. Waiting slides start when a display checks in. An active slide expires on schedule even if the display closes. | A shared server clock keeps displays on the same queue and avoids consuming all future slides while the screen is closed. Network and image loading may shorten the visible time slightly. |
| One host runs the demo for browsers on a trusted local network. People who can reach the display URL can watch the same slideshow. | The assignment describes a shared event screen. The public GitHub submission is for source code. |
