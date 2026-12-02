# Architecture

Flask serves the upload form, display, private photo library, and API endpoints from one process. The browser uses native forms and lightweight JavaScript for previews, feedback, and timed playback. SQLite stores visits and queue state on the host, and Pillow validates and normalizes the uploaded images. This keeps setup to one Python environment and one shared database.

```mermaid
flowchart LR
    Visitor["Visitor browser"] -->|"Upload with consent or manage by return code"| App["Flask"]
    App -->|"Decode and normalize"| Pillow
    App <-->|"Save batch or advance queue"| DB[("SQLite")]
    Screen["TV or computer browser"] -->|"Poll current slide"| App
    App -->|"Current image and remaining time"| Screen
```

| Table | Key fields | Purpose |
| --- | --- | --- |
| `visitors` | `id`, `name_key`, `code_hash` | Holds the normalized name and hashed return code. |
| `photos` | `id`, `visitor_id`, `jpeg` | Stores consented photos for replay. |
| `queue` | `id`, `photo_id`, `started_at` | Holds the ordered playback jobs. Its separate slide IDs are never reused. |

Uploads decode before taking the database write lock. One transaction records all new images and queues both the new and previous images. The display poll starts the first waiting item and removes expired jobs. Photo requests return only the active image for that slide ID and set `Cache-Control: no-store`.

The private library checks the visitor's name and code on each request. Removing photos deletes their queued jobs and stored images in one transaction. Withdrawing consent also deletes the visitor record. An open display sees the updated queue on its next check.
