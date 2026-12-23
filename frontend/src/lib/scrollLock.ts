import * as React from "react";

let lockCount = 0;
let savedHtmlOverflow = "";
let savedHtmlOverscroll = "";
let savedBodyOverflow = "";
let savedBodyOverscroll = "";
let savedBodyTouchAction = "";

/**
 * Prevents background page scrolling while mobile drawers, menus, or modals are open,
 * while still allowing scroll inside explicit `.sidebar-scroll` / overlay containers.
 */
export function useScrollLock(active: boolean): void {
  React.useEffect(() => {
    if (!active || typeof document === "undefined") return;

    const html = document.documentElement;
    const body = document.body;

    if (lockCount === 0) {
      savedHtmlOverflow = html.style.overflow;
      savedHtmlOverscroll = html.style.overscrollBehavior;
      savedBodyOverflow = body.style.overflow;
      savedBodyOverscroll = body.style.overscrollBehavior;
      savedBodyTouchAction = body.style.touchAction;

      html.style.overflow = "hidden";
      html.style.overscrollBehavior = "none";
      body.style.overflow = "hidden";
      body.style.overscrollBehavior = "none";
      body.style.touchAction = "none";
    }
    lockCount += 1;

    const onTouchMove = (ev: TouchEvent) => {
      const target = ev.target as HTMLElement | null;
      if (!target) return;
      if (target.closest("textarea, input[type='range'], select")) return;

      const scrollable = target.closest<HTMLElement>(
        ".sidebar-scroll, [data-scrollable-overlay='true']"
      );
      if (!scrollable || scrollable.scrollHeight <= scrollable.clientHeight + 1) {
        if (ev.cancelable) ev.preventDefault();
      }
    };

    document.addEventListener("touchmove", onTouchMove, { passive: false });

    return () => {
      document.removeEventListener("touchmove", onTouchMove);
      lockCount = Math.max(0, lockCount - 1);
      if (lockCount === 0) {
        html.style.overflow = savedHtmlOverflow;
        html.style.overscrollBehavior = savedHtmlOverscroll;
        body.style.overflow = savedBodyOverflow;
        body.style.overscrollBehavior = savedBodyOverscroll;
        body.style.touchAction = savedBodyTouchAction;
      }
    };
  }, [active]);
}
