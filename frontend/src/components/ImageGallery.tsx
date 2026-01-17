import React, { useState } from 'react';
import { Star, Trash2, ZoomIn } from 'lucide-react';
import { itemsApi, getImageUrl } from '../services/api';

export interface ImageData {
  url: string;
  thumbnail: string;
  is_primary: boolean;
  source: string;
  uploaded_at: string;
}

interface ImageGalleryProps {
  itemId: number;
  images: ImageData[];
  onDelete?: (index: number) => void;
  onSetPrimary?: (index: number) => void;
  onImageClick?: (index: number) => void;
}

export const ImageGallery: React.FC<ImageGalleryProps> = ({
  itemId,
  images,
  onDelete,
  onSetPrimary,
  onImageClick
}) => {
  const [deletingIndex, setDeletingIndex] = useState<number | null>(null);

  const handleDelete = async (index: number) => {
    if (!window.confirm('Are you sure you want to delete this image?')) {
      return;
    }

    setDeletingIndex(index);
    try {
      await itemsApi.deleteImage(itemId, index);

      if (onDelete) {
        onDelete(index);
      }
    } catch (err) {
      console.error('Delete failed:', err);
      alert('Failed to delete image');
    } finally {
      setDeletingIndex(null);
    }
  };

  const handleSetPrimary = async (index: number) => {
    try {
      await itemsApi.setPrimaryImage(itemId, index);

      if (onSetPrimary) {
        onSetPrimary(index);
      }
    } catch (err) {
      console.error('Set primary failed:', err);
      alert('Failed to set primary image');
    }
  };

  if (images.length === 0) {
    return (
      <div className="text-center py-12 bg-gray-50 dark:bg-gray-800 rounded-lg border-2 border-dashed border-gray-300 dark:border-gray-600">
        <p className="text-gray-500 dark:text-gray-400">No images yet</p>
        <p className="text-sm text-gray-400 dark:text-gray-500 mt-1">
          Upload images to get started
        </p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-4">
      {images.map((image, index) => (
        <div
          key={index}
          className="relative group bg-white dark:bg-gray-800 rounded-lg overflow-hidden shadow-sm hover:shadow-md transition-shadow"
        >
          {/* Image */}
          <div
            className="aspect-square cursor-pointer relative"
            onClick={() => onImageClick?.(index)}
          >
            <img
              src={getImageUrl(image.thumbnail)}
              alt={`Image ${index + 1}`}
              className="w-full h-full object-cover"
            />

            {/* Primary badge */}
            {image.is_primary && (
              <div className="absolute top-2 left-2 bg-yellow-500 text-white px-2 py-1 rounded-full text-xs font-medium flex items-center gap-1">
                <Star className="h-3 w-3 fill-current" />
                Primary
              </div>
            )}

            {/* Zoom overlay */}
            <div className="absolute inset-0 bg-black/0 group-hover:bg-black/20 transition-colors flex items-center justify-center">
              <ZoomIn className="h-8 w-8 text-white opacity-0 group-hover:opacity-100 transition-opacity" />
            </div>
          </div>

          {/* Action buttons */}
          <div className="p-2 flex gap-1 bg-gray-50 dark:bg-gray-700">
            {!image.is_primary && (
              <button
                onClick={() => handleSetPrimary(index)}
                className="flex-1 px-2 py-1 text-xs bg-white dark:bg-gray-600 hover:bg-yellow-50 dark:hover:bg-yellow-900/20 border border-gray-300 dark:border-gray-500 rounded transition-colors flex items-center justify-center gap-1"
                title="Set as primary"
              >
                <Star className="h-3 w-3" />
                <span>Primary</span>
              </button>
            )}

            <button
              onClick={() => handleDelete(index)}
              disabled={deletingIndex === index}
              className="px-2 py-1 text-xs bg-white dark:bg-gray-600 hover:bg-red-50 dark:hover:bg-red-900/20 border border-gray-300 dark:border-gray-500 rounded transition-colors flex items-center justify-center gap-1 text-red-600 dark:text-red-400 disabled:opacity-50"
              title="Delete image"
            >
              <Trash2 className="h-3 w-3" />
              {deletingIndex === index ? 'Deleting...' : 'Delete'}
            </button>
          </div>

          {/* Source indicator */}
          <div className="px-2 pb-2 text-xs text-gray-500 dark:text-gray-400">
            {image.source === 'user_upload' ? 'Uploaded' : 'AliExpress'}
          </div>
        </div>
      ))}
    </div>
  );
};
