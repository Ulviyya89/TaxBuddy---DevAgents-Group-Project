// A modal sheet on the native <dialog>: focus is trapped, Esc closes it, the page behind is inert.

import { X } from "lucide-react";
import type { ReactNode } from "react";
import { useEffect, useId, useRef } from "react";

export function Sheet({
  open,
  onClose,
  title,
  subtitle,
  children,
  footer,
  wide = false,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const openRef = useRef(open);
  const backdropDown = useRef(false);
  const titleId = useId();
  openRef.current = open;

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal?.();
    if (!open && dialog.open) dialog.close?.();
  }, [open]);

  return (
    <dialog
      ref={ref}
      onClose={() => {
        if (openRef.current) onClose();
      }}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onPointerDown={(event) => {
        backdropDown.current = event.target === ref.current;
      }}
      onClick={(event) => {
        if (backdropDown.current && event.target === ref.current) onClose();
        backdropDown.current = false;
      }}
      aria-labelledby={titleId}
      className={`m-auto w-[calc(100%-24px)] ${wide ? "max-w-2xl" : "max-w-lg"} rounded-[22px] bg-surface p-0 text-ink shadow-lift backdrop:bg-black/30 backdrop:backdrop-blur-sm open:enter`}
    >
      {open && (
        <div className="flex max-h-[90dvh] flex-col">
          <div className="flex items-start justify-between gap-4 px-6 pt-5 pb-3">
            <div>
              <h2 id={titleId} className="text-[20px] font-semibold tracking-tight">
                {title}
              </h2>
              {subtitle && <p className="mt-0.5 text-[14px] text-ink-2">{subtitle}</p>}
            </div>
            <button
              onClick={onClose}
              aria-label="Close"
              className="grid size-8 shrink-0 place-items-center rounded-full bg-surface-2 text-ink-2 hover:bg-surface-3"
            >
              <X className="size-4" aria-hidden />
            </button>
          </div>
          <div className="min-h-0 overflow-y-auto overscroll-contain px-4 pb-5 sm:px-6">{children}</div>
          {footer && <div className="flex shrink-0 flex-wrap justify-end gap-2 border-t border-hairline px-6 py-4">{footer}</div>}
        </div>
      )}
    </dialog>
  );
}
