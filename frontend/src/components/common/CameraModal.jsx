import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Camera, X, RefreshCw, Check, AlertCircle, Image as ImageIcon, VideoOff } from 'lucide-react';
import Button from './Button';

/**
 * CameraModal
 * Opens device webcam / phone camera to capture physical diagnostic documents,
 * lab reports, X-rays, or patient symptom photos.
 *
 * Props:
 * - isOpen: boolean
 * - onClose: () => void
 * - onCapture: (file: File) => void
 * - title: string (default: "Camera Document & Scan Capture")
 * - subtitle: string
 */
export function CameraModal({
  isOpen,
  onClose,
  onCapture,
  title = 'Camera Document & Scan Capture',
  subtitle = 'Position the report or X-ray in the viewfinder frame and capture a high-clarity snapshot.',
}) {
  const videoRef = useRef(null);
  const canvasRef = useRef(null);
  const [stream, setStream] = useState(null);
  const [capturedImage, setCapturedImage] = useState(null);
  const [capturedBlob, setCapturedBlob] = useState(null);
  const [facingMode, setFacingMode] = useState('environment'); // default to back camera for docs/X-rays
  const [cameraError, setCameraError] = useState(null);
  const [isInitializing, setIsInitializing] = useState(false);
  const [flashEffect, setFlashEffect] = useState(false);

  const stopStream = useCallback(() => {
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
      setStream(null);
    }
  }, [stream]);

  const startCamera = useCallback(async (mode = 'environment') => {
    setIsInitializing(true);
    setCameraError(null);
    setCapturedImage(null);
    setCapturedBlob(null);

    // Stop existing stream first
    if (stream) {
      stream.getTracks().forEach((track) => track.stop());
    }

    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error('Camera access is not supported by this browser or secure context (requires HTTPS or localhost).');
      }

      let mediaStream;
      try {
        mediaStream = await navigator.mediaDevices.getUserMedia({
          video: {
            facingMode: { ideal: mode },
            width: { ideal: 1920 },
            height: { ideal: 1080 },
          },
          audio: false,
        });
      } catch (err) {
        // Fallback to any available video device
        mediaStream = await navigator.mediaDevices.getUserMedia({
          video: true,
          audio: false,
        });
      }

      setStream(mediaStream);
      if (videoRef.current) {
        videoRef.current.srcObject = mediaStream;
      }
    } catch (err) {
      console.warn('Camera initialization error:', err);
      let msg = 'Could not access camera. Please verify camera permissions in your browser.';
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        msg = 'Camera permission was denied. Please allow camera access in your browser address bar.';
      } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
        msg = 'No video camera detected on this system. You can choose a file from your device instead.';
      }
      setCameraError(msg);
    } finally {
      setIsInitializing(false);
    }
  }, [stream]);

  useEffect(() => {
    if (isOpen) {
      startCamera(facingMode);
    } else {
      stopStream();
      setCapturedImage(null);
      setCapturedBlob(null);
      setCameraError(null);
    }
    return () => {
      stopStream();
    };
  }, [isOpen]);

  const toggleFacingMode = () => {
    const nextMode = facingMode === 'environment' ? 'user' : 'environment';
    setFacingMode(nextMode);
    startCamera(nextMode);
  };

  const handleCapture = () => {
    if (!videoRef.current || !canvasRef.current) return;

    const video = videoRef.current;
    const canvas = canvasRef.current;
    const width = video.videoWidth || 1280;
    const height = video.videoHeight || 720;

    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, width, height);

    // Flash animation
    setFlashEffect(true);
    setTimeout(() => setFlashEffect(false), 200);

    canvas.toBlob(
      (blob) => {
        if (!blob) return;
        setCapturedBlob(blob);
        const previewUrl = URL.createObjectURL(blob);
        setCapturedImage(previewUrl);
        stopStream();
      },
      'image/jpeg',
      0.95
    );
  };

  const handleRetake = () => {
    if (capturedImage) {
      URL.revokeObjectURL(capturedImage);
    }
    setCapturedImage(null);
    setCapturedBlob(null);
    startCamera(facingMode);
  };

  const handleConfirm = () => {
    if (!capturedBlob) return;
    const timestamp = new Date().toISOString().replace(/[-:T.]/g, '').slice(0, 14);
    const fileName = `camera_scan_${timestamp}.jpg`;
    const file = new File([capturedBlob], fileName, { type: 'image/jpeg' });
    onCapture(file);
    handleClose();
  };

  const handleClose = () => {
    stopStream();
    if (capturedImage) {
      URL.revokeObjectURL(capturedImage);
    }
    setCapturedImage(null);
    setCapturedBlob(null);
    onClose();
  };

  const handleFallbackFileSelect = (e) => {
    const file = e.target.files?.[0];
    if (file) {
      onCapture(file);
      handleClose();
    }
  };

  if (!isOpen) return null;

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        background: 'rgba(15, 23, 42, 0.75)',
        backdropFilter: 'blur(4px)',
        zIndex: 99999,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '1rem',
      }}
      className="animate-fade-in"
    >
      <div
        style={{
          background: '#0f172a',
          color: '#ffffff',
          borderRadius: '16px',
          maxWidth: '740px',
          width: '100%',
          overflow: 'hidden',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.5)',
          display: 'flex',
          flexDirection: 'column',
          border: '1px solid #334155',
        }}
      >
        {/* Modal Header */}
        <div
          style={{
            padding: '1rem 1.5rem',
            borderBottom: '1px solid #334155',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            background: '#1e293b',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem' }}>
            <div
              style={{
                width: '36px',
                height: '36px',
                borderRadius: '8px',
                background: '#0284c7',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Camera size={20} color="#ffffff" />
            </div>
            <div>
              <h3 style={{ fontSize: '1.125rem', fontWeight: 800, margin: 0, color: '#f8fafc' }}>{title}</h3>
              <p style={{ fontSize: '0.75rem', color: '#94a3b8', margin: 0 }}>{subtitle}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleClose}
            style={{
              background: 'transparent',
              border: 'none',
              color: '#94a3b8',
              cursor: 'pointer',
              padding: '0.5rem',
              borderRadius: '8px',
            }}
          >
            <X size={20} />
          </button>
        </div>

        {/* Viewfinder Canvas Area */}
        <div
          style={{
            position: 'relative',
            background: '#020617',
            minHeight: '380px',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            overflow: 'hidden',
          }}
        >
          {flashEffect && (
            <div
              style={{
                position: 'absolute',
                inset: 0,
                background: '#ffffff',
                zIndex: 50,
                opacity: 0.8,
                transition: 'opacity 0.2s',
              }}
            />
          )}

          {cameraError ? (
            <div
              style={{
                padding: '2rem',
                textAlign: 'center',
                maxWidth: '480px',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: '1rem',
              }}
            >
              <div
                style={{
                  width: '56px',
                  height: '56px',
                  borderRadius: '50%',
                  background: '#f43f5e20',
                  color: '#fb7185',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <VideoOff size={28} />
              </div>
              <div>
                <h4 style={{ fontSize: '1rem', fontWeight: 700, color: '#f8fafc', marginBottom: '0.25rem' }}>
                  Camera Not Accessible
                </h4>
                <p style={{ fontSize: '0.8125rem', color: '#94a3b8', lineHeight: 1.5 }}>{cameraError}</p>
              </div>

              <div style={{ display: 'flex', gap: '0.75rem', marginTop: '0.5rem' }}>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => startCamera(facingMode)}
                  style={{ color: '#f8fafc', borderColor: '#475569' }}
                >
                  <RefreshCw size={14} /> Retry Camera
                </Button>

                <label
                  className="btn btn-primary"
                  style={{
                    padding: '0.45rem 1rem',
                    fontSize: '0.8125rem',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '0.5rem',
                  }}
                >
                  <ImageIcon size={14} /> Select File from Device
                  <input
                    type="file"
                    accept="image/*,.pdf"
                    style={{ display: 'none' }}
                    onChange={handleFallbackFileSelect}
                  />
                </label>
              </div>
            </div>
          ) : capturedImage ? (
            <div style={{ position: 'relative', width: '100%', height: '100%', maxHeight: '420px', display: 'flex', justifyContent: 'center' }}>
              <img
                src={capturedImage}
                alt="Captured document snapshot"
                style={{
                  maxWidth: '100%',
                  maxHeight: '420px',
                  objectFit: 'contain',
                  borderRadius: '4px',
                }}
              />
              <div
                style={{
                  position: 'absolute',
                  top: '12px',
                  left: '12px',
                  background: 'rgba(16, 185, 129, 0.9)',
                  color: '#ffffff',
                  padding: '4px 10px',
                  borderRadius: '20px',
                  fontSize: '0.75rem',
                  fontWeight: 700,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '4px',
                }}
              >
                <Check size={14} /> Snapshot Captured
              </div>
            </div>
          ) : (
            <>
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                style={{
                  width: '100%',
                  maxHeight: '420px',
                  objectFit: 'cover',
                }}
              />

              {/* Viewfinder Target Reticle for Document / X-Ray Scanning */}
              <div
                style={{
                  position: 'absolute',
                  inset: '20px',
                  border: '2px dashed rgba(255, 255, 255, 0.4)',
                  borderRadius: '12px',
                  pointerEvents: 'none',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <div
                  style={{
                    color: 'rgba(255, 255, 255, 0.7)',
                    background: 'rgba(15, 23, 42, 0.6)',
                    padding: '6px 14px',
                    borderRadius: '20px',
                    fontSize: '0.75rem',
                    fontWeight: 600,
                  }}
                >
                  Align Report or X-Ray Within Frame
                </div>
              </div>
            </>
          )}

          {/* Hidden Canvas for Frame Capture */}
          <canvas ref={canvasRef} style={{ display: 'none' }} />
        </div>

        {/* Modal Controls Bar */}
        <div
          style={{
            padding: '1rem 1.5rem',
            background: '#1e293b',
            borderTop: '1px solid #334155',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '0.75rem',
          }}
        >
          <div>
            {!capturedImage && !cameraError && (
              <Button
                variant="outline"
                size="sm"
                onClick={toggleFacingMode}
                disabled={isInitializing}
                style={{ color: '#cbd5e1', borderColor: '#475569', display: 'flex', alignItems: 'center', gap: '0.375rem' }}
              >
                <RefreshCw size={14} className={isInitializing ? 'animate-spin' : ''} />
                Switch Camera ({facingMode === 'environment' ? 'Back' : 'Front'})
              </Button>
            )}
          </div>

          <div style={{ display: 'flex', gap: '0.75rem', alignItems: 'center' }}>
            {capturedImage ? (
              <>
                <Button variant="outline" onClick={handleRetake} style={{ color: '#f8fafc', borderColor: '#64748b' }}>
                  <RefreshCw size={14} /> Retake Photo
                </Button>
                <Button
                  variant="primary"
                  onClick={handleConfirm}
                  style={{ background: '#059669', color: '#ffffff', display: 'flex', alignItems: 'center', gap: '0.5rem' }}
                >
                  <Check size={16} /> Use Photo & Scan
                </Button>
              </>
            ) : (
              !cameraError && (
                <>
                  <Button variant="ghost" onClick={handleClose} style={{ color: '#94a3b8' }}>
                    Cancel
                  </Button>
                  <Button
                    variant="primary"
                    onClick={handleCapture}
                    disabled={isInitializing}
                    style={{
                      background: 'linear-gradient(135deg, #0284c7 0%, #0369a1 100%)',
                      padding: '0.625rem 1.5rem',
                      fontWeight: 700,
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.5rem',
                    }}
                  >
                    <Camera size={18} /> Capture Snapshot
                  </Button>
                </>
              )
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default CameraModal;

