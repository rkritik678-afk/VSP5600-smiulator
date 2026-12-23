import { useEffect, type ReactNode } from "react";
import { X, ChevronLeft, ChevronRight, HelpCircle, Loader2 } from "lucide-react";
import { ErrorPanel } from "./ErrorPanel";
import type { BackendErrorInfo } from "@/api/types";

export interface WizardStep {
  label: string;
  content: ReactNode;
  canProceed?: boolean;
}

interface WizardDialogProps {
  open: boolean;
  title: string;
  steps: WizardStep[];
  currentStep: number;
  onStepChange: (step: number) => void;
  onClose: () => void;
  onFinish: () => void | Promise<void>;
  finishLabel?: string;
  submitting?: boolean;
  error?: BackendErrorInfo | string | null;
  onClearError?: () => void;
  widthClass?: string;
  danger?: boolean;
}

export function WizardDialog({
  open,
  title,
  steps,
  currentStep,
  onStepChange,
  onClose,
  onFinish,
  finishLabel = "Finish",
  submitting = false,
  error,
  onClearError,
  widthClass = "max-w-[660px]",
  danger = false,
}: WizardDialogProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !submitting) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose, submitting]);

  if (!open) return null;
  const activeStep = steps[currentStep] ?? steps[0];
  const isFirst = currentStep === 0;
  const isLast = currentStep === steps.length - 1;
  const canNext = activeStep?.canProceed !== false;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`w-full ${widthClass} border border-[#22252a] bg-[#f4f5f7] shadow-2xl flex flex-col max-h-[88vh]`}
      >
        {/* Dark HDvM-SN Title Bar matching ref_10.jpg Edit Ports modal */}
        <div className="sn-title-bar flex h-8 items-center justify-between px-3 text-white border-b border-[#1c1e22]">
          <span className="text-[12px] font-semibold tracking-tight">{title}</span>
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="grid size-5 place-items-center border border-[#5a5e66] bg-[#3a3d42] text-white hover:bg-[#c23b3b] cursor-pointer disabled:opacity-50"
            aria-label="Close dialog"
          >
            <X className="size-3.5" />
          </button>
        </div>

        {/* Step Breadcrumb Strip matching ref_10.jpg */}
        <div className="flex items-center gap-1 bg-[#25282c] px-2.5 py-1.5 border-b border-[#15171a] overflow-x-auto">
          {steps.map((step, idx) => {
            const active = idx === currentStep;
            const done = idx < currentStep;
            return (
              <div key={step.label} className="flex items-center gap-1 shrink-0">
                <button
                  type="button"
                  disabled={submitting || idx > currentStep}
                  onClick={() => onStepChange(idx)}
                  className={`px-2.5 py-0.5 text-[11px] font-semibold rounded-[2px] border cursor-pointer disabled:cursor-default ${
                    active
                      ? "bg-[#1f5fb8] text-white border-[#4c89dc]"
                      : done
                        ? "bg-[#3d4147] text-[#dce2ea] border-[#52565e]"
                        : "bg-transparent text-[#8d949e] border-transparent"
                  }`}
                >
                  {idx + 1}. {step.label}
                </button>
                {idx < steps.length - 1 && (
                  <ChevronRight className="size-3 text-[#707680]" />
                )}
              </div>
            );
          })}
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto sn-scrollbar bg-white p-4 space-y-3 text-[12px] text-[#1e2024]">
          {error && <ErrorPanel error={error} onDismiss={onClearError} />}
          {activeStep?.content}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between border-t border-[#c5c9cf] bg-[#e6e9ec] px-3 py-2">
          <span className="text-[10px] text-[#5b626c] font-mono">
            {submitting ? "Executing against authoritative backend..." : `Step ${currentStep + 1} of ${steps.length}`}
          </span>
          <div className="flex items-center gap-1.5">
            {steps.length > 1 && (
              <button
                type="button"
                className="sn-btn-light px-2.5"
                disabled={isFirst || submitting}
                onClick={() => onStepChange(Math.max(0, currentStep - 1))}
              >
                <ChevronLeft className="size-3" /> Back
              </button>
            )}
            {!isLast && (
              <button
                type="button"
                className="sn-btn sn-btn-primary px-3"
                disabled={!canNext || submitting}
                onClick={() => onStepChange(Math.min(steps.length - 1, currentStep + 1))}
              >
                Next <ChevronRight className="size-3" />
              </button>
            )}
            <button
              type="button"
              className={`sn-btn px-3 ${danger && isLast ? "sn-btn-danger" : isLast ? "sn-btn-primary" : ""}`}
              disabled={!isLast || !canNext || submitting}
              onClick={() => void onFinish()}
            >
              {submitting && <Loader2 className="size-3 animate-spin" />}
              {finishLabel}
            </button>
            <button
              type="button"
              className="sn-btn-light px-3"
              disabled={submitting}
              onClick={onClose}
            >
              Cancel
            </button>
            <span className="grid size-[22px] place-items-center border border-[#a8aeb6] bg-[#f4f5f7] text-[#4c535d]" title="All changes are validated and executed by the VSP 5600 backend engine.">
              <HelpCircle className="size-3" />
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  targetLabel?: string;
  confirmLabel?: string;
  danger?: boolean;
  submitting?: boolean;
  error?: BackendErrorInfo | string | null;
  onConfirm: () => void | Promise<void>;
  onCancel: () => void;
}

export function ConfirmDialog({
  open,
  title,
  description,
  targetLabel,
  confirmLabel = "Confirm",
  danger = true,
  submitting = false,
  error,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  return (
    <WizardDialog
      open={open}
      title={title}
      currentStep={0}
      onStepChange={() => {}}
      onClose={onCancel}
      onFinish={onConfirm}
      finishLabel={confirmLabel}
      submitting={submitting}
      error={error}
      danger={danger}
      widthClass="max-w-[460px]"
      steps={[
        {
          label: "Confirm Operation",
          content: (
            <div className="space-y-3">
              <p className="text-[12px] leading-relaxed text-[#2c3137]">{description}</p>
              {targetLabel && (
                <div className="border border-[#c9cdd3] bg-[#f4f6f8] px-3 py-2 font-mono text-[11px] text-[#1e2024]">
                  Target: <strong>{targetLabel}</strong>
                </div>
              )}
            </div>
          ),
        },
      ]}
    />
  );
}
