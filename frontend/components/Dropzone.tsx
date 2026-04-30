"use client";

import { useCallback, useRef, useState } from "react";

interface Props {
  label: string;
  accept?: string;
  file: File | null;
  onFile: (file: File | null) => void;
}

export function Dropzone({ label, accept, file, onFile }: Props) {
  const [over, setOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleDrop = useCallback(
    (e: React.DragEvent<HTMLDivElement>) => {
      e.preventDefault();
      setOver(false);
      if (e.dataTransfer.files && e.dataTransfer.files[0]) onFile(e.dataTransfer.files[0]);
    },
    [onFile]
  );

  return (
    <div
      className={`dropzone${over ? " over" : ""}`}
      onClick={() => inputRef.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={handleDrop}
    >
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        onChange={(e) => onFile(e.target.files?.[0] ?? null)}
      />
      {file ? (
        <div>
          <div style={{ fontWeight: 600 }}>{file.name}</div>
          <div className="muted" style={{ fontSize: 13, marginTop: 4 }}>
            {(file.size / 1024).toFixed(1)} KB · {file.type || "unknown type"}
          </div>
          <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>
            Click to choose a different file
          </div>
        </div>
      ) : (
        <div>
          <div style={{ fontWeight: 600 }}>{label}</div>
          <div className="muted" style={{ fontSize: 13, marginTop: 4 }}>
            Click or drag-and-drop a file here
          </div>
        </div>
      )}
    </div>
  );
}
