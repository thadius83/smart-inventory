import React, { useState, useEffect } from 'react';
import { ImageUpload } from './ImageUpload';
import { ImageGallery, ImageData } from './ImageGallery';
import { ImageModal } from './ImageModal';
import { Image as ImageIcon } from 'lucide-react';
import { itemsApi } from '../services/api';

interface ImageManagerProps {
  itemId: number;
  onImagesChange?: () => void;
}

export const ImageManager: React.FC<ImageManagerProps> = ({ itemId, onImagesChange }) => {
  const [images, setImages] = useState<ImageData[]>([]);
  const [loading, setLoading] = useState(true);
  const [showUpload, setShowUpload] = useState(false);
  const [modalIndex, setModalIndex] = useState<number | null>(null);

  const loadImages = async () => {
    try {
      const data = await itemsApi.getImages(itemId);
      setImages(data);
      // Notify parent that images have changed
      if (onImagesChange) {
        onImagesChange();
      }
    } catch (err) {
      console.error('Failed to load images:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadImages();
  }, [itemId]);

  const handleUploadComplete = () => {
    setShowUpload(false);
    loadImages();
  };

  const handleDelete = () => {
    loadImages();
  };

  const handleSetPrimary = () => {
    loadImages();
  };

  const handleImageClick = (index: number) => {
    setModalIndex(index);
  };

  const handleModalNavigate = (newIndex: number) => {
    setModalIndex(newIndex);
  };

  if (loading) {
    return (
      <div className="animate-pulse">
        <div className="h-8 bg-gray-200 dark:bg-gray-700 rounded w-32 mb-4" />
        <div className="grid grid-cols-4 gap-4">
          {[1, 2, 3, 4].map(i => (
            <div key={i} className="aspect-square bg-gray-200 dark:bg-gray-700 rounded-lg" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ImageIcon className="h-5 w-5 text-gray-600 dark:text-gray-400" />
          <h3 className="text-lg font-semibold text-gray-900 dark:text-gray-100">
            Images
          </h3>
          <span className="text-sm text-gray-500 dark:text-gray-400">
            ({images.length} / 10)
          </span>
        </div>

        {images.length < 10 && (
          <button
            onClick={() => setShowUpload(!showUpload)}
            className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors text-sm font-medium"
          >
            {showUpload ? 'Hide Upload' : 'Upload Images'}
          </button>
        )}
      </div>

      {/* Upload section */}
      {showUpload && (
        <div className="border border-gray-200 dark:border-gray-700 rounded-lg p-4 bg-gray-50 dark:bg-gray-800">
          <ImageUpload
            itemId={itemId}
            onUploadComplete={handleUploadComplete}
            maxFiles={10 - images.length}
          />
        </div>
      )}

      {/* Gallery */}
      <ImageGallery
        itemId={itemId}
        images={images}
        onDelete={handleDelete}
        onSetPrimary={handleSetPrimary}
        onImageClick={handleImageClick}
      />

      {/* Full-size modal */}
      {modalIndex !== null && (
        <ImageModal
          images={images}
          currentIndex={modalIndex}
          onClose={() => setModalIndex(null)}
          onNavigate={handleModalNavigate}
        />
      )}

      {/* Helper text */}
      {images.length === 0 && !showUpload && (
        <div className="text-center py-8">
          <p className="text-sm text-gray-500 dark:text-gray-400">
            Click "Upload Images" to add photos for this item
          </p>
        </div>
      )}
    </div>
  );
};
