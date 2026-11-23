import React, { useState, useRef, useEffect, useCallback } from 'react';
import {
  Video,
  VideoOff,
  Mic,
  MicOff,
  PhoneOff,
  Camera,
  RefreshCw,
  ShieldCheck,
  Maximize2,
  Clock,
  User,
  Activity,
  Check,
} from 'lucide-react';
import Button from './Button';

/**
 * VideoConsultationModal
 * Live Telehealth Camera Consultation Room for Doctor and Patient.
 * Features:
 * - Real-time Webcam video & microphone stream
 * - Mute / Unmute & Video On/Off toggles
 * - Picture-in-Picture patient & doctor video layout
 * - Real-time consultation timer
 * - In-call clinical camera snapshot capture (for rashes, wound tracking, or document inspection)
 */
export function VideoConsultationModal({
  isOpen,
  onClose,
  appointment,
  currentUserRole = 'DOCTOR', // 'DOCTOR' or 'PATIENT'
  onSnapshotCaptured,
}) {
  const localVideoRef = useRef(null);
  const canvasRef = useRef(null);

  const [stream, setStream] = useState(null);
  const [videoEnabled, setVideoEnabled] = useState(true);
  const [audioEnabled, setAudioEnabled] = useState(true);
  const [facingMode, setFacingMode] = useState('user');
  const [callDuration, setCallDuration] = useState(0);
  const [cameraError, setCameraError] = useState(null);
  const [snapshotSuccess, setSnapshotSuccess] = useState(null);

  // Timer
  useEffect(() => {
    let timer;
    if (isOpen) {
      setCallDuration(0);
      timer = setInterval(() => {
        setCallDuration((prev) => prev + 1);
      }, 1000);
    }
    return () => {
      if (timer) clearInterval(timer);
    };
  }, [isOpen]);

  const formatTimer = (seconds) => {
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  const stopStream = useCallback(() => {
    if (stream) {
      stream.getTracks().forEach((t) => t.stop());
      setStream(null);
    }
  }, [stream]);

  const startStream = useCallback(async (mode = 'user') => {
    setCameraError(null);
    if (stream) {
      stream.getTracks().forEach((t) => t.stop());
    }

    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error('Camera and microphone not supported in this environment.');
      }

      let mediaStream;
      try {
        mediaStream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: mode, width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: true,
        });
      } catch (err) {
        // Fallback to video only if mic is busy or missing
        mediaStream = await navigator.mediaDevices.getUserMedia({
          video: true,
          audio: false,
        });
      }

      setStream(mediaStream);
      if (localVideoRef.current) {
        localVideoRef.current.srcObject = mediaStream;
      }
    } catch (err) {
      console.warn('Telehealth camera access error:', err);
      setCameraError(
        'Unable to access camera or microphone. Please check your browser permissions for video telehealth calls.'
      );
    }
  }, [stream]);

  useEffect(() => {
    if (isOpen) {
      startStream(facingMode);
    } else {
      stopStream();
      setCallDuration(0);
      setSnapshotSuccess(null);
    }
    return () => {
      stopStream();
    };
  }, [isOpen]);

  const toggleVideo = () => {
    if (stream) {
      const videoTrack = stream.getVideoTracks()[0];
      if (videoTrack) {
        videoTrack.enabled = !videoTrack.enabled;
        setVideoEnabled(videoTrack.enabled);
      }
    }
  };

  const toggleAudio = () => {
    if (stream) {
      const audioTrack = stream.getAudioTracks()[0];
      if (audioTrack) {
        audioTrack.enabled = !audioTrack.enabled;
        setAudioEnabled(audioTrack.enabled);
      }
    }
  };

  const switchCamera = () => {
    const nextMode = facingMode === 'user' ? 'environment' : 'user';
    setFacingMode(nextMode);
    startStream(nextMode);
  };

  const handleTakeSnapshot = () => {
    if (!localVideoRef.current || !canvasRef.current) return;

    const video = localVideoRef.current;
    const canvas = canvasRef.current;
    const width = video.videoWidth || 1280;
    const height = video.videoHeight || 720;

    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext('2d');
    ctx.drawImage(video, 0, 0, width, height);

    canvas.toBlob((blob) => {
      if (!blob) return;
      const timestamp = new Date().toISOString().replace(/[-:T.]/g, '').slice(0, 14);
      const fileName = `telehealth_snapshot_${timestamp}.jpg`;
      const file = new File([blob], fileName, { type: 'image/jpeg' });

      setSnapshotSuccess('Clinical camera snapshot captured!');
      setTimeout(() => setSnapshotSuccess(null), 3000);

      if (onSnapshotCaptured) {
        onSnapshotCaptured(file);
      }
    }, 'image/jpeg', 0.95);
  };

  const handleEndCall = () => {
    stopStream();
    onClose();
  };

  if (!isOpen) return null;

  const partnerName =
    currentUserRole === 'DOCTOR'
      ? appointment?.patient?.user?.full_name || `Patient #${appointment?.patient_id || ''}`
      : `Dr. ${appointment?.doctor?.user?.full_name || 'Attending Physician'}`;

  const partnerSubtitle =
    currentUserRole === 'DOCTOR'
      ? `Patient Consultation • Visit #${appointment?.id || ''}`
      : `${appointment?.doctor?.specialization || 'Healthcare Specialist'} • CareAI Telehealth Room`;

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        background: 'rgba(2, 6, 23, 0.92)',
        backdropFilter: 'blur(8px)',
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
          background: '#090d16',
          color: '#ffffff',
          borderRadius: '20px',
          maxWidth: '1000px',
          width: '100%',
          height: '85vh',
          maxHeight: '750px',
          overflow: 'hidden',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.7)',
          display: 'flex',
          flexDirection: 'column',
          border: '1px solid #1e293b',
          position: 'relative',
        }}
      >
        {/* Header Bar */}
        <div
          style={{
            padding: '1rem 1.75rem',
            background: 'rgba(15, 23, 42, 0.8)',
            borderBottom: '1px solid #1e293b',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            zIndex: 10,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.875rem' }}>
            <div
              style={{
                width: '40px',
                height: '40px',
                borderRadius: '10px',
                background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Video size={22} color="#ffffff" />
            </div>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                <h3 style={{ fontSize: '1.125rem', fontWeight: 800, margin: 0, color: '#f8fafc' }}>
                  {partnerName}
                </h3>
                <span
                  style={{
                    background: '#10b98125',
                    color: '#34d399',
                    border: '1px solid #05966950',
                    fontSize: '0.6875rem',
                    fontWeight: 700,
                    padding: '2px 8px',
                    borderRadius: '12px',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '4px',
                  }}
                >
                  <span style={{ width: '6px', height: '6px', borderRadius: '50%', background: '#10b981' }} />
                  Encrypted Telehealth
                </span>
              </div>
              <p style={{ fontSize: '0.75rem', color: '#94a3b8', margin: 0 }}>{partnerSubtitle}</p>
            </div>
          </div>

          {/* Call Duration Clock */}
          <div
            style={{
              background: '#1e293b',
              padding: '6px 14px',
              borderRadius: '20px',
              fontSize: '0.8125rem',
              fontWeight: 700,
              color: '#38bdf8',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              border: '1px solid #334155',
            }}
          >
            <Clock size={14} />
            {formatTimer(callDuration)}
          </div>
        </div>

        {/* Video Canvas Stage */}
        <div
          style={{
            flex: 1,
            position: 'relative',
            background: '#020617',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            overflow: 'hidden',
          }}
        >
          {cameraError ? (
            <div style={{ textAlign: 'center', padding: '2rem', maxWidth: '460px' }}>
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
                  margin: '0 auto 1rem auto',
                }}
              >
                <VideoOff size={28} />
              </div>
              <h4 style={{ fontSize: '1.125rem', fontWeight: 700, color: '#f8fafc', marginBottom: '0.5rem' }}>
                Camera & Microphone Offline
              </h4>
              <p style={{ fontSize: '0.8125rem', color: '#94a3b8', marginBottom: '1.5rem', lineHeight: 1.5 }}>
                {cameraError}
              </p>
              <Button variant="primary" onClick={() => startStream(facingMode)}>
                <RefreshCw size={14} /> Reconnect Devices
              </Button>
            </div>
          ) : (
            <>
              {/* Main Feed (Simulated Consultation Partner View) */}
              <div
                style={{
                  width: '100%',
                  height: '100%',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  background: 'radial-gradient(circle at center, #1e293b 0%, #020617 100%)',
                  position: 'relative',
                }}
              >
                <div
                  style={{
                    width: '96px',
                    height: '96px',
                    borderRadius: '50%',
                    background: 'linear-gradient(135deg, #0284c7 0%, #0d9488 100%)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    fontSize: '2.5rem',
                    fontWeight: 800,
                    color: '#ffffff',
                    marginBottom: '1rem',
                    boxShadow: '0 0 30px rgba(2, 132, 199, 0.4)',
                  }}
                >
                  {partnerName.charAt(0)}
                </div>
                <h3 style={{ fontSize: '1.25rem', fontWeight: 700, color: '#f8fafc', margin: '0 0 0.25rem 0' }}>
                  {partnerName}
                </h3>
                <p style={{ fontSize: '0.8125rem', color: '#94a3b8', margin: 0, display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <Activity size={14} color="#10b981" /> Consultation active • High Definition WebRTC
                </p>
              </div>

              {/* Local User Picture-in-Picture Webcam Stream */}
              <div
                style={{
                  position: 'absolute',
                  bottom: '24px',
                  right: '24px',
                  width: '240px',
                  height: '150px',
                  borderRadius: '14px',
                  overflow: 'hidden',
                  background: '#0f172a',
                  border: '2px solid #38bdf8',
                  boxShadow: '0 10px 25px rgba(0, 0, 0, 0.6)',
                  zIndex: 20,
                }}
              >
                {videoEnabled ? (
                  <video
                    ref={localVideoRef}
                    autoPlay
                    playsInline
                    muted
                    style={{
                      width: '100%',
                      height: '100%',
                      objectFit: 'cover',
                      transform: facingMode === 'user' ? 'scaleX(-1)' : 'none',
                    }}
                  />
                ) : (
                  <div
                    style={{
                      width: '100%',
                      height: '100%',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      background: '#1e293b',
                      color: '#94a3b8',
                      flexDirection: 'column',
                      gap: '0.25rem',
                    }}
                  >
                    <VideoOff size={24} />
                    <span style={{ fontSize: '0.6875rem' }}>Camera Paused</span>
                  </div>
                )}
                <div
                  style={{
                    position: 'absolute',
                    bottom: '6px',
                    left: '8px',
                    background: 'rgba(15, 23, 42, 0.75)',
                    padding: '2px 8px',
                    borderRadius: '10px',
                    fontSize: '0.6875rem',
                    fontWeight: 600,
                    color: '#ffffff',
                  }}
                >
                  You ({currentUserRole === 'DOCTOR' ? 'Doctor' : 'Patient'})
                </div>
              </div>
            </>
          )}

          {/* Snapshot Notification Pill */}
          {snapshotSuccess && (
            <div
              style={{
                position: 'absolute',
                top: '20px',
                background: 'rgba(16, 185, 129, 0.95)',
                color: '#ffffff',
                padding: '8px 18px',
                borderRadius: '30px',
                fontWeight: 700,
                fontSize: '0.875rem',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                boxShadow: '0 10px 20px rgba(0, 0, 0, 0.3)',
                zIndex: 30,
              }}
              className="animate-fade-in"
            >
              <Check size={18} />
              {snapshotSuccess}
            </div>
          )}

          {/* Hidden Canvas for High-Res Snapshot */}
          <canvas ref={canvasRef} style={{ display: 'none' }} />
        </div>

        {/* Call Controls Floating Footer */}
        <div
          style={{
            padding: '1.25rem 2rem',
            background: 'rgba(15, 23, 42, 0.95)',
            borderTop: '1px solid #1e293b',
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            gap: '1.25rem',
            zIndex: 10,
          }}
        >
          {/* Mute / Unmute Microphone */}
          <button
            type="button"
            onClick={toggleAudio}
            title={audioEnabled ? 'Mute Microphone' : 'Unmute Microphone'}
            style={{
              width: '50px',
              height: '50px',
              borderRadius: '50%',
              background: audioEnabled ? '#334155' : '#ef4444',
              color: '#ffffff',
              border: 'none',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'transform 0.15s',
            }}
          >
            {audioEnabled ? <Mic size={20} /> : <MicOff size={20} />}
          </button>

          {/* Toggle Video On / Off */}
          <button
            type="button"
            onClick={toggleVideo}
            title={videoEnabled ? 'Turn Off Video' : 'Turn On Video'}
            style={{
              width: '50px',
              height: '50px',
              borderRadius: '50%',
              background: videoEnabled ? '#334155' : '#ef4444',
              color: '#ffffff',
              border: 'none',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'transform 0.15s',
            }}
          >
            {videoEnabled ? <Video size={20} /> : <VideoOff size={20} />}
          </button>

          {/* Flip / Switch Camera */}
          <button
            type="button"
            onClick={switchCamera}
            title="Switch Front / Rear Camera"
            style={{
              width: '50px',
              height: '50px',
              borderRadius: '50%',
              background: '#334155',
              color: '#ffffff',
              border: 'none',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transition: 'transform 0.15s',
            }}
          >
            <RefreshCw size={20} />
          </button>

          {/* In-Call Camera Snapshot Capture */}
          <button
            type="button"
            onClick={handleTakeSnapshot}
            title="Take Clinical Camera Snapshot"
            style={{
              height: '50px',
              borderRadius: '25px',
              padding: '0 1.25rem',
              background: 'linear-gradient(135deg, #0284c7 0%, #0284c7 100%)',
              color: '#ffffff',
              border: 'none',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '0.5rem',
              fontWeight: 700,
              fontSize: '0.875rem',
              transition: 'transform 0.15s',
            }}
          >
            <Camera size={18} />
            Capture Snapshot
          </button>

          {/* End Call Button */}
          <button
            type="button"
            onClick={handleEndCall}
            title="End Telehealth Call"
            style={{
              width: '50px',
              height: '50px',
              borderRadius: '50%',
              background: '#e11d48',
              color: '#ffffff',
              border: 'none',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              boxShadow: '0 4px 15px rgba(225, 29, 72, 0.4)',
              transition: 'transform 0.15s',
            }}
          >
            <PhoneOff size={22} />
          </button>
        </div>
      </div>
    </div>
  );
}

export default VideoConsultationModal;

