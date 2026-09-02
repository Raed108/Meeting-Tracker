import React, { useEffect, useState, useRef } from 'react';
import { getMeetingTranscript, type TranscriptSegment } from '../services/api';
import html2pdf from 'html2pdf.js';



interface MeetingTranscriptProps {
  roomCode: string;
  meetingEnded: boolean;
}

function mergeConsecutiveSegments(
  segments: TranscriptSegment[]
): TranscriptSegment[] {
  if (segments.length === 0) return [];

  const merged: TranscriptSegment[] = [];
  for (const segment of segments) {
    const previous = merged[merged.length - 1];
    if (
      previous &&
      previous.participant_id === segment.participant_id
    ) {
      previous.end_time = segment.end_time;
      previous.absolute_end = segment.absolute_end;
      previous.meeting_end = segment.meeting_end;
      previous.text = `${previous.text} ${segment.text}`.trim();
    } else {
      merged.push({ ...segment });
    }
  }
  return merged;
}

function formatTime(seconds: number) {
  const safeSeconds = Math.max(0, seconds);
  const minutes = Math.floor(safeSeconds / 60);
  const remainingSeconds = safeSeconds % 60;
  return `${minutes.toString().padStart(2, '0')}:${remainingSeconds
    .toFixed(1)
    .padStart(4, '0')}`;
}

export default function MeetingTranscript({
  roomCode,
  meetingEnded,
}: MeetingTranscriptProps) {
  const [segments, setSegments] = useState<TranscriptSegment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copySuccess, setCopySuccess] = useState(false);
  const [pdfLoading, setPdfLoading] = useState(false);
  const transcriptRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    let intervalId: number | null = null;

    async function loadTranscript() {
      try {
        const response = await getMeetingTranscript(roomCode);
        if (cancelled) return;

        const sortedSegments = [...response.segments].sort(
          (a, b) => a.meeting_start - b.meeting_start
        );
        const mergedSegments = mergeConsecutiveSegments(sortedSegments);
        setSegments(mergedSegments);
        setLoading(false);

        // Clear interval when transcription is complete or failed
        if (response.status === 'completed' || response.status === 'failed') {
          if (intervalId !== null) {
            window.clearInterval(intervalId);
            intervalId = null;
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load transcript');
          setLoading(false);
        }
      }
    }

    loadTranscript();

    if (meetingEnded) {
      // Initial delay before polling
      const timeoutId = window.setTimeout(() => {
        if (!intervalId) {
          intervalId = window.setInterval(loadTranscript, 3000);
        }
      }, 500);

      return () => {
        cancelled = true;
        window.clearTimeout(timeoutId);
        if (intervalId !== null) {
          window.clearInterval(intervalId);
          intervalId = null;
        }
      };
    }

    return () => {
      cancelled = true;
    };
  }, [roomCode, meetingEnded]);

  // ============================================
  // Copy transcript to clipboard
  // ============================================
  const handleCopy = async () => {
    if (segments.length === 0) return;

    const formattedText = segments
      .map(
        (seg) =>
          `[${formatTime(seg.meeting_start)}] ${seg.participant_name}${
            seg.is_host ? ' (Host)' : ''
          }:\n${seg.text}\n`
      )
      .join('\n');

    try {
      await navigator.clipboard.writeText(formattedText);
      setCopySuccess(true);
      setTimeout(() => setCopySuccess(false), 3000);
    } catch (err) {
      console.error('Failed to copy:', err);
      // Fallback: use document.execCommand
      const textarea = document.createElement('textarea');
      textarea.value = formattedText;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      document.body.removeChild(textarea);
      setCopySuccess(true);
      setTimeout(() => setCopySuccess(false), 3000);
    }
  };


// ============================================
// Download transcript as PDF - Professional Version
// ============================================
const handleDownloadPDF = () => {
  if (segments.length === 0 || !transcriptRef.current) return;

  setPdfLoading(true);

  const element = transcriptRef.current;

  const opt = {
    margin: [10, 10, 10, 10],
    filename: `transcript_${roomCode}.pdf`,
    image: { type: 'jpeg', quality: 0.98 },
    html2canvas: {
      scale: 2,
      useCORS: true,
      backgroundColor: '#ffffff',
      logging: false,
    },
    jsPDF: {
      unit: 'mm',
      format: 'a4',
      orientation: 'portrait',
    },
    pagebreak: { mode: ['avoid-all', 'css', 'legacy'] },
  };

  html2pdf()
    .set(opt)
    .from(element)
    .save()
    .then(() => {
      setPdfLoading(false);
    })
    .catch((error) => {
      console.error('PDF generation failed:', error);
      alert('Failed to generate PDF. Please try again.');
      setPdfLoading(false);
    });
};
  // ============================================
  // Render
  // ============================================

  if (loading && segments.length === 0) {
    return (
      <div className="transcript-container">
        <p className="loading-text">Loading transcript...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="transcript-container">
        <p className="error-text">{error}</p>
      </div>
    );
  }

  if (segments.length === 0) {
    return (
      <div className="transcript-container">
        <p className="empty-text">
          {meetingEnded
            ? 'Transcription is still processing...'
            : 'No transcript available yet.'}
        </p>
      </div>
    );
  }

  // Get the full plain text for copy
  const fullText = segments
    .map((seg) => `${seg.participant_name}: ${seg.text}`)
    .join('\n');

  return (
    <div className="transcript-container">
      {/* Header with actions */}
      <div className="transcript-header">
        <h2 className="transcript-title">📝 Meeting Transcript</h2>
        <div className="transcript-actions">
          <button
            className={`action-btn copy-btn ${copySuccess ? 'success' : ''}`}
            onClick={handleCopy}
            title="Copy transcript to clipboard"
          >
            {copySuccess ? '✅ Copied!' : '📋 Copy'}
          </button>
          <button
            className="action-btn pdf-btn"
            onClick={handleDownloadPDF}
            disabled={pdfLoading}
            title="Download as PDF"
          >
            {pdfLoading ? '⏳ Generating...' : '📄 PDF'}
          </button>
        </div>
      </div>

      {/* Transcript content - wrapped for PDF capture */}
      <div className="transcript-content" ref={transcriptRef}>
        {segments.map((segment) => (
          <div key={segment.id} className="transcript-item">
            <div className="speaker-row">
              <span className="speaker-name">
                {segment.participant_name}
                {segment.is_host && ' (Host)'}
              </span>
              <span className="timestamp">
                {formatTime(segment.meeting_start)}
              </span>
            </div>
            <div className="transcript-text">{segment.text}</div>
          </div>
        ))}
      </div>
    </div>
  );
}