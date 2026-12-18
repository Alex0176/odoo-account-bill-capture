/* Copyright 2026 Biricon IT Services GmbH. License AGPL-3.0 or later.
 *
 * The preview of the document next to a bill (PDF.js in an iframe) remembers rotation and zoom per
 * document: turned and enlarged once, readable every time it is opened again. */
import { onWillUnmount, useEffect } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { AttachmentView } from "@mail/core/common/attachment_view";

const SAVE_DELAY = 700;
const WAIT_STEP = 150;
const WAIT_MAX = 80;

patch(AttachmentView.prototype, {
    setup() {
        super.setup(...arguments);
        this.billOrm = useService("orm");
        this.billStop = null;
        useEffect(
            (iframe, attachmentId) => {
                this.billStopWatching();
                if (iframe && attachmentId && this.props.threadModel === "account.move") {
                    this.billWatch(iframe, attachmentId);
                }
                return () => this.billStopWatching();
            },
            () => [
                this.iframeViewerPdfRef.el,
                this.state.thread?.message_main_attachment_id?.id,
            ]
        );
        onWillUnmount(() => this.billStopWatching());
    },

    billStopWatching() {
        if (this.billStop) {
            this.billStop();
            this.billStop = null;
        }
    },

    /** Applies the saved view once PDF.js has loaded the pages and saves what the user changes. */
    billWatch(iframe, attachmentId) {
        let cancelled = false;
        let timer = null;
        let eventBus = null;
        let handlers = [];
        let tries = 0;
        let applying = true;
        const stop = () => {
            cancelled = true;
            clearTimeout(timer);
            if (eventBus) {
                for (const [name, fn] of handlers) {
                    eventBus.off(name, fn);
                }
            }
        };
        this.billStop = stop;

        const save = (app) => {
            clearTimeout(timer);
            timer = setTimeout(() => {
                if (cancelled) {
                    return;
                }
                const viewer = app.pdfViewer;
                this.billOrm
                    .call("ir.attachment", "bill_save_view_state", [
                        attachmentId,
                        viewer.pagesRotation || 0,
                        String(viewer.currentScaleValue || ""),
                    ])
                    .catch(() => {});
            }, SAVE_DELAY);
        };

        const start = async () => {
            const app = iframe.contentWindow && iframe.contentWindow.PDFViewerApplication;
            if (!app || !app.initialized || !app.pdfViewer || !app.eventBus) {
                if (!cancelled && tries++ < WAIT_MAX) {
                    setTimeout(start, WAIT_STEP);
                }
                return;
            }
            if (eventBus) {
                for (const [name, fn] of handlers) {
                    eventBus.off(name, fn);
                }
                handlers = [];
            }
            eventBus = app.eventBus;
            let state = { rotation: 0, zoom: "" };
            try {
                state = await this.billOrm.call("ir.attachment", "bill_get_view_state", [attachmentId]);
            } catch {
                /* no saved view: the viewer stays as it is */
            }
            if (cancelled) {
                return;
            }
            const apply = () => {
                applying = true;
                if (state.rotation) {
                    app.pdfViewer.pagesRotation = state.rotation;
                }
                if (state.zoom) {
                    app.pdfViewer.currentScaleValue = state.zoom;
                }
                setTimeout(() => (applying = false), 300);
            };
            handlers = [
                ["rotationchanging", () => !applying && save(app)],
                ["scalechanging", () => !applying && save(app)],
            ];
            for (const [name, fn] of handlers) {
                eventBus.on(name, fn);
            }
            if (app.pdfViewer.pagesCount) {
                apply();
            } else {
                const onLoaded = () => {
                    eventBus.off("pagesloaded", onLoaded);
                    apply();
                };
                eventBus.on("pagesloaded", onLoaded);
            }
        };

        // the iframe is (re)loaded with the document: wait for it, then start
        if (iframe.contentDocument && iframe.contentDocument.readyState === "complete") {
            start();
        }
        iframe.addEventListener("load", start, { once: true });
        const previousStop = stop;
        this.billStop = () => {
            iframe.removeEventListener("load", start);
            previousStop();
        };
    },
});
