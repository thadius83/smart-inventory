import React, { useEffect } from 'react';
import { X, ChevronLeft, ChevronRight } from 'lucide-react';
import { ImageData } from './ImageGallery';
import { getImageUrl } from '../services/api';
import { formatDateTime } from '../utils/date';

interface ImageModalProps {
  images: ImageData[];
  currentIndex: number;
  onClose: () => void;
  onNavigate?: (newIndex: number) => void;
}

export const ImageModal: React.FC<ImageModalProps> = ({
  images,
  currentIndex,
  onClose,
  onNavigate
}) => {
  const currentImage = images[currentIndex];

  // Keyboard navigation
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      } else if (e.key === 'ArrowLeft' && currentIndex > 0) {
        onNavigate?.(currentIndex - 1);
      } else if (e.key === 'ArrowRight' && currentIndex < images.length - 1) {
        onNavigate?.(currentIndex + 1);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [currentIndex, images.length, onClose, onNavigate]);

  // Prevent body scroll when modal is open
  useEffect(() => {
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = 'unset';
    };
  }, []);

  return (
    <div
      className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4"
      onClick={onClose}
    >
      {/* Close button */}
      <button
        onClick={onClose}
        className="absolute top-4 right-4 p-2 bg-white/10 hover:bg-white/20 rounded-full text-white transition-colors"
      >
        <X className="h-6 w-6" />
      </button>

      {/* Navigation - Left */}
      {currentIndex > 0 && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onNavigate?.(currentIndex - 1);
          }}
          className="absolute left-4 p-2 bg-white/10 hover:bg-white/20 rounded-full text-white transition-colors"
        >
          <ChevronLeft className="h-8 w-8" />
        </button>
      )}

      {/* Navigation - Right */}
      {currentIndex < images.length - 1 && (
        <button
          onClick={(e) => {
            e.stopPropagation();
            onNavigate?.(currentIndex + 1);
          }}
          className="absolute right-4 p-2 bg-white/10 hover:bg-white/20 rounded-full text-white transition-colors"
        >
          <ChevronRight className="h-8 w-8" />
        </button>
      )}

      {/* Image container */}
      <div
        className="max-w-7xl max-h-full"
        onClick={(e) => e.stopPropagation()}
      >
        <img
          src={getImageUrl(currentImage.url)}
          alt={`Image ${currentIndex + 1}`}
          className="max-w-full max-h-[85vh] object-contain rounded-lg"
        />

        {/* Image info */}
        <div className="mt-4 text-center text-white">
          <p className="text-sm">
            Image {currentIndex + 1} of {images.length}
            {currentImage.is_primary && (
              <span className="ml-2 px-2 py-0.5 bg-yellow-500 text-white rounded text-xs">
                Primary
              </span>
            )}
          </p>
          <p className="text-xs text-gray-400 mt-1">
            {currentImage.source === 'user_upload' ? 'Uploaded' : 'From AliExpress'} •{' '}
            {formatDateTime(currentImage.uploaded_at)}
          </p>
        </div>
      </div>
    </div>
  );
};
