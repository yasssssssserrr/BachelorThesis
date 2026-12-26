/**
 * Browser-local GeoJSON / Scenario JSON drag-and-drop and file-picker controller.
 * Runs parsing inside geojson-worker.js with progress reporting and clean cancel.
 */

export class LocalImporter {
  constructor({ fileInput, dropTarget, dropOverlay, onStart, onProgress, onComplete, onError, onCancel }) {
    this.fileInput = fileInput;
    this.dropTarget = dropTarget;
    this.dropOverlay = dropOverlay;
    this.onStart = onStart;
    this.onProgress = onProgress;
    this.onComplete = onComplete;
    this.onError = onError;
    this.onCancel = onCancel;
    this.worker = null;
    this._dragDepth = 0;

    this._bind();
  }

  _bind() {
    if (this.fileInput) {
      this.fileInput.addEventListener("change", () => {
        const files = Array.from(this.fileInput.files || []);
        this.fileInput.value = "";
        if (files.length) this.importFiles(files);
      });
    }

    if (this.dropTarget) {
      this.dropTarget.addEventListener("dragenter", (ev) => {
        ev.preventDefault();
        this._dragDepth++;
        if (this.dropOverlay) this.dropOverlay.hidden = false;
      });
      this.dropTarget.addEventListener("dragover", (ev) => {
        ev.preventDefault();
      });
      this.dropTarget.addEventListener("dragleave", () => {
        this._dragDepth = Math.max(0, this._dragDepth - 1);
        if (this._dragDepth === 0 && this.dropOverlay) this.dropOverlay.hidden = true;
      });
      this.dropTarget.addEventListener("drop", (ev) => {
        ev.preventDefault();
        this._dragDepth = 0;
        if (this.dropOverlay) this.dropOverlay.hidden = true;
        const files = Array.from(ev.dataTransfer?.files || []).filter((f) => {
          const lower = f.name.toLowerCase();
          return lower.endsWith(".geojson") || lower.endsWith(".json");
        });
        if (files.length) this.importFiles(files);
      });
    }
  }

  importFiles(files, tOriginUnix = 1735714800) {
    this.cancel(false);
    if (this.onStart) this.onStart(files.map((f) => f.name));

    this.worker = new Worker(new URL("./geojson-worker.js", import.meta.url), { type: "module" });
    this.worker.onmessage = (ev) => {
      const msg = ev.data;
      if (msg.type === "progress") {
        if (this.onProgress) this.onProgress(msg.pct, msg.features);
      } else if (msg.type === "done") {
        this._cleanupWorker();
        if (this.onComplete) this.onComplete(msg);
      } else if (msg.type === "error") {
        this._cleanupWorker();
        if (this.onError) this.onError(msg.message);
      }
    };
    this.worker.onerror = (err) => {
      this._cleanupWorker();
      if (this.onError) this.onError(err.message || "Worker failed to parse file.");
    };

    this.worker.postMessage({ files, tOriginUnix });
  }

  cancel(notify = true) {
    if (this.worker) {
      this.worker.terminate();
      this.worker = null;
      if (notify && this.onCancel) this.onCancel();
    }
  }

  _cleanupWorker() {
    if (this.worker) {
      this.worker.terminate();
      this.worker = null;
    }
  }
}
