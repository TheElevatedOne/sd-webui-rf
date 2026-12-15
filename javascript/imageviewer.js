// Full size image viewer, opened by clicking an image in a result gallery or the live preview.
//  - the image fits the window; when it is larger than that a magnifier shows on it: click to see it at
//    full size (drag or scroll to move around), click again to fit it
//  - opened from the live preview it keeps showing the newest preview while the image is being made, and
//    switches to the finished image when generation ends
//  - toolbar (top right): position in the gallery, Save, Tile, Close; arrows / keys switch images

const viewer = {live: false, zoomed: false, tiled: false, timer: null, waitFor: null};

// the result gallery of the visible generation tab, and the image it shows (big preview, else the first)
function viewerGallery() {
    const tab = visibleGenerationTab();
    return tab ? gradioApp().querySelector(`#tab_${tab} .gradio-gallery[id$="_gallery"]`) : null;
}

function galleryResultSrc() {
    const gallery = viewerGallery();
    const img = gallery?.querySelector('.media-button img') || gallery?.querySelector('.thumbnail-item img');
    return img?.src || null;
}

function viewerEl(id) {
    return gradioApp().getElementById(id) || document.getElementById(id);
}

function closeModal() {
    const modal = viewerEl("lightboxModal");
    if (modal) modal.style.display = "none";
    viewer.live = false;
    if (viewer.timer) {
        clearInterval(viewer.timer);
        viewer.timer = null;
    }
}

function visibleLivePreview() {
    const tab = visibleGenerationTab();
    const scope = tab ? gradioApp().getElementById("tab_" + tab) : gradioApp();
    const imgs = scope ? scope.querySelectorAll('.livePreview > img') : [];
    return imgs.length ? imgs[imgs.length - 1] : null;
}

function setViewerSource(src) {
    const modalImage = viewerEl("modalImage");
    if (!src || modalImage.src === src) return;
    modalImage.src = src;
    if (viewer.tiled) viewerEl("lightboxModal").style.setProperty('background-image', `url(${src})`);
}

function updateViewerChrome() {
    const modal = viewerEl("lightboxModal");
    if (!modal) return;
    modal.classList.toggle("viewer-live", viewer.live);
    modal.classList.toggle("viewer-tiled", viewer.tiled);
    const counter = viewerEl("modal_counter");
    const buttons = all_gallery_buttons();
    const index = selected_gallery_index();
    counter.textContent = !viewer.live && buttons.length > 1 && index >= 0 ? `${index + 1} / ${buttons.length}` : "";
    modal.classList.toggle("viewer-single", viewer.live || buttons.length < 2);
    viewerEl("modal_save").style.display = visibleGenerationTab() && !viewer.live ? "" : "none";
    updateZoomState();
}

// whether the image is shown smaller than it is, i.e. clicking it can show more
function updateZoomState() {
    const modal = viewerEl("lightboxModal");
    const img = viewerEl("modalImage");
    if (!modal || !img) return;
    let canZoom = false;
    if (!viewer.tiled && img.naturalWidth) {
        if (viewer.zoomed) {
            canZoom = true;
        } else {
            const rect = img.getBoundingClientRect();
            canZoom = img.naturalWidth > Math.ceil(rect.width) + 1 || img.naturalHeight > Math.ceil(rect.height) + 1;
        }
    }
    modal.classList.toggle("viewer-can-zoom", canZoom);
    modal.classList.toggle("viewer-zoomed", viewer.zoomed && canZoom);
}

function modalZoomSet(modalImage, enable) {
    viewer.zoomed = !!enable;
    if (modalImage) modalImage.classList.toggle('modalImageFullscreen', viewer.zoomed);
    updateZoomState();
}

function modalZoomToggle(event) {
    modalZoomSet(viewerEl("modalImage"), !viewer.zoomed);
    event?.stopPropagation();
}

function updateModalImage() {
    if (viewer.live) {
        const preview = visibleLivePreview();
        if (preview) {
            viewer.endedAt = null;
            setViewerSource(preview.src);
            updateViewerChrome();
            return;
        }
        // generation finished: show the result once the gallery has it (or give up when there is none)
        viewer.endedAt = viewer.endedAt || Date.now();
        const result = galleryResultSrc();
        if ((result && result !== viewer.waitFor) || Date.now() - viewer.endedAt > 15000) {
            viewer.live = false;
            viewer.waitFor = null;
            if (result) setViewerSource(result);
        }
        updateViewerChrome();
        return;
    }
    const preview = opts.js_live_preview_in_modal_lightbox ? visibleLivePreview() : null;
    if (preview) {
        setViewerSource(preview.src);
    } else {
        const current = selected_gallery_button();
        const img = current?.querySelector('img');
        if (img) setViewerSource(img.src);
    }
    updateViewerChrome();
}

function showModal(event) {
    const source = event.target || event.srcElement;
    const modal = viewerEl("lightboxModal");
    viewer.live = !!source.closest?.('.livePreview');
    viewer.waitFor = viewer.live ? galleryResultSrc() : null;  // the previous result, still in the gallery
    viewer.tiled = false;
    modal.style.removeProperty('background-image');
    setViewerSource(source.src || source.querySelector?.('img')?.src);
    modalZoomSet(viewerEl("modalImage"), !!opts.js_modal_lightbox_full_size);
    if (viewer.live) {
        // the progress bar swaps preview images in without a UI update; follow them
        if (viewer.timer) clearInterval(viewer.timer);
        viewer.timer = setInterval(() => {
            if (!viewer.live || modal.style.display === "none") {
                clearInterval(viewer.timer);
                viewer.timer = null;
                return;
            }
            updateModalImage();
        }, 250);
    } else {
        updateModalImage();
    }
    modal.style.display = "flex";
    updateViewerChrome();
    modal.focus();
    event.stopPropagation();
}

function negmod(n, m) {
    return ((n % m) + m) % m;
}

function modalImageSwitch(offset) {
    const galleryButtons = all_gallery_buttons();
    if (viewer.live || galleryButtons.length < 2) return;
    const result = selected_gallery_index();
    if (result === -1) return;
    const nextButton = galleryButtons[negmod(result + offset, galleryButtons.length)];
    nextButton.click();
    setViewerSource(nextButton.querySelector('img')?.src);
    setTimeout(() => {
        updateViewerChrome();
        viewerEl("lightboxModal").focus();
    }, 10);
}

function updateOnBackgroundChange() {
    const modal = viewerEl("lightboxModal");
    if (modal && modal.style.display !== "none" && modal.offsetParent !== null) {
        updateModalImage();
    }
}

function visibleGenerationTab() {
    return generationTabs.find(tabname => {
        const tab = gradioApp().getElementById("tab_" + tabname);
        return tab && tab.style.display != "none";
    });
}

function saveImage() {
    const tabname = visibleGenerationTab();
    if (tabname) {
        gradioApp().getElementById("save_" + tabname)?.click();
    } else {
        console.error("missing implementation for saving modal of this type");
    }
}

function modalSaveImage(event) {
    saveImage();
    event.stopPropagation();
}

function modalNextImage(event) {
    modalImageSwitch(1);
    event.stopPropagation();
}

function modalPrevImage(event) {
    modalImageSwitch(-1);
    event.stopPropagation();
}

function modalTileImageToggle(event) {
    const modal = viewerEl("lightboxModal");
    viewer.tiled = !viewer.tiled;
    if (viewer.tiled) {
        modal.style.setProperty('background-image', `url(${viewerEl("modalImage").src})`);
    } else {
        modal.style.removeProperty('background-image');
    }
    updateViewerChrome();
    event?.stopPropagation();
}

// kept for extensions that call it; the viewer follows the live preview by itself now
function modalLivePreviewToggle(event) {
    opts.js_live_preview_in_modal_lightbox = !opts.js_live_preview_in_modal_lightbox;
    updateModalImage();
    event?.stopPropagation();
}

function modalKeyHandler(event) {
    switch (event.key) {
    case "s":
        saveImage();
        break;
    case "ArrowLeft":
        modalPrevImage(event);
        break;
    case "ArrowRight":
        modalNextImage(event);
        break;
    case "Escape":
        closeModal();
        break;
    case " ":
    case "z":
        modalZoomToggle(event);
        event.preventDefault();
        break;
    }
}

function setupImageForLightbox(e) {
    if (e.dataset.modded) {
        return;
    }

    e.dataset.modded = true;
    e.style.userSelect = 'none';

    e.addEventListener('mousedown', function(evt) {
        if (evt.button == 1) {
            open(evt.target.src);
            evt.preventDefault();
            return;
        }
    }, true);

    e.addEventListener('click', function(evt) {
        if (!opts.js_modal_lightbox || evt.button != 0) return;
        if (evt.target.tagName !== 'IMG') return;
        evt.preventDefault();
        showModal(evt);
    }, true);
}

// a new result shows big in the gallery (Gradio otherwise lists it as a small thumbnail)
function showNewResultsBig() {
    gradioApp().querySelectorAll('[id$="_results"] .gradio-gallery[id$="_gallery"]').forEach(gallery => {
        if (!gallery.offsetParent || gallery.querySelector('.livePreview, .media-button')) return;
        const first = gallery.querySelector('.grid-container .thumbnail-item');
        const src = first?.querySelector('img')?.src;
        if (!src || gallery.dataset.shownBig === src) return;
        gallery.dataset.shownBig = src;
        first.click();
    });
}

onAfterUiUpdate(function() {
    showNewResultsBig();
    var fullImg_preview = gradioApp().querySelectorAll('.gradio-gallery .media-button img, .gradio-gallery > button > button > img, .gradio-gallery > .livePreview');
    if (fullImg_preview != null) {
        fullImg_preview.forEach(setupImageForLightbox);
    }
    updateOnBackgroundChange();
});

function viewerButton(id, label, title, onClick) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'viewerButton';
    if (id) button.id = id;
    button.title = title;
    button.innerHTML = `<span class="viewerIcon viewerIcon-${label.toLowerCase()}"></span><span>${label}</span>`;
    button.addEventListener('click', onClick, true);
    return button;
}

document.addEventListener("DOMContentLoaded", function() {
    const modal = document.createElement('div');
    modal.id = "lightboxModal";
    modal.tabIndex = 0;
    modal.addEventListener('keydown', modalKeyHandler, true);
    // a click on the backdrop (not the image or a control) closes the viewer
    modal.addEventListener('click', function(event) {
        if (event.target === modal || event.target.id === 'modalStage') closeModal();
    });

    const bar = document.createElement('div');
    bar.className = 'modalControls';
    const live = document.createElement('span');
    live.className = 'viewerLiveBadge';
    live.textContent = 'Live preview';
    live.title = 'The image as it is being generated; it switches to the result when generation ends';
    bar.appendChild(live);
    const counter = document.createElement('span');
    counter.id = 'modal_counter';
    counter.className = 'viewerCounter';
    bar.appendChild(counter);
    bar.appendChild(viewerButton('modal_save', 'Save', 'Save this image to the output folder (S)', modalSaveImage));
    bar.appendChild(viewerButton('modal_tile', 'Tile', 'Show the image repeated, to check that it tiles seamlessly', modalTileImageToggle));
    bar.appendChild(viewerButton('modal_close', 'Close', 'Close the viewer (Esc)', function(event) {
        closeModal();
        event.stopPropagation();
    }));
    modal.appendChild(bar);

    const stage = document.createElement('div');
    stage.id = 'modalStage';
    const frame = document.createElement('div');
    frame.className = 'modalFrame';
    const modalImage = document.createElement('img');
    modalImage.id = 'modalImage';
    modalImage.draggable = false;
    modalImage.tabIndex = 0;
    modalImage.addEventListener('keydown', modalKeyHandler, true);
    modalImage.addEventListener('load', updateZoomState);
    frame.appendChild(modalImage);
    const magnifier = document.createElement('span');
    magnifier.className = 'viewerMagnifier';
    magnifier.title = 'Click to see the image at full size';
    frame.appendChild(magnifier);
    stage.appendChild(frame);
    modal.appendChild(stage);

    // click toggles full size; dragging a full-size image moves it instead
    let drag = null;
    frame.addEventListener('mousedown', function(event) {
        if (event.button !== 0) return;
        drag = {x: event.clientX, y: event.clientY, left: stage.scrollLeft, top: stage.scrollTop, moved: false};
        event.preventDefault();
    });
    window.addEventListener('mousemove', function(event) {
        if (!drag) return;
        const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
        if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
        if (viewer.zoomed && drag.moved) {
            stage.scrollLeft = drag.left - dx;
            stage.scrollTop = drag.top - dy;
        }
    });
    window.addEventListener('mouseup', function() {
        setTimeout(() => {
            drag = null;
        }, 0);
    });
    frame.addEventListener('click', function(event) {
        event.stopPropagation();
        if (drag?.moved || viewer.tiled) return;
        if (!modal.classList.contains('viewer-can-zoom')) return;
        const rect = modalImage.getBoundingClientRect();
        const fx = (event.clientX - rect.left) / rect.width, fy = (event.clientY - rect.top) / rect.height;
        modalZoomToggle(event);
        if (viewer.zoomed) {
            // keep the clicked point under the mouse
            stage.scrollLeft = fx * modalImage.naturalWidth - (event.clientX - stage.getBoundingClientRect().left);
            stage.scrollTop = fy * modalImage.naturalHeight - (event.clientY - stage.getBoundingClientRect().top);
        }
    });
    window.addEventListener('resize', updateZoomState);

    const modalPrev = document.createElement('a');
    modalPrev.className = 'modalPrev';
    modalPrev.title = 'Previous image (←)';
    modalPrev.tabIndex = 0;
    modalPrev.addEventListener('click', modalPrevImage, true);
    modalPrev.addEventListener('keydown', modalKeyHandler, true);
    modal.appendChild(modalPrev);

    const modalNext = document.createElement('a');
    modalNext.className = 'modalNext';
    modalNext.title = 'Next image (→)';
    modalNext.tabIndex = 0;
    modalNext.addEventListener('click', modalNextImage, true);
    modalNext.addEventListener('keydown', modalKeyHandler, true);
    modal.appendChild(modalNext);

    document.body.appendChild(modal);
});
