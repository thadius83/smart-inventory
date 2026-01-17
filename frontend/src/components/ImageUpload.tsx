import React, { useCallback, useState } from 'react';
import { useDropzone } from 'react-dropzone';
import { Upload, X } from 'lucide-react';
import { itemsApi } from '../services/api';

interface ImageUploadProps {
  itemId: number;
  onUploadComplete?: () => void;
  maxFiles?: number;
}

interface FileWithPreview extends File {
  preview: string;
}

export const ImageUpload: React.FC<ImageUploadProps> = ({
  itemId,
  onUploadComplete,
  maxFiles = 10
}) => {
  const [uploading, setUploading] = useState(false);
  const [previews, setPreviews] = useState<FileWithPreview[]>([]);
  const [uploadProgress, setUploadProgress] = useState<{ [key: string]: number }>({});
  const [error, setError] = useState<string | null>(null);
  const [uploadMode, setUploadMode] = useState<'file' | 'url'>('file');
  const [imageUrl, setImageUrl] = useState('');

  const onDrop = useCallback((acceptedFiles: File[]) => {
    setError(null);

    // Create previews
    const filesWithPreviews = acceptedFiles.map(file =>
      Object.assign(file, {
        preview: URL.createObjectURL(file)
      })
    );

    setPreviews(prev => [...prev, ...filesWithPreviews]);
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'image/jpeg': ['.jpg', '.jpeg'],
      'image/png': ['.png'],
      'image/webp': ['.webp']
    },
    maxSize: 10 * 1024 * 1024, // 10MB
    maxFiles: maxFiles,
    multiple: true
  });

  const removePreview = (index: number) => {
    setPreviews(prev => {
      const newPreviews = [...prev];
      URL.revokeObjectURL(newPreviews[index].preview);
      newPreviews.splice(index, 1);
      return newPreviews;
    });
  };

  const uploadImages = async () => {
    if (previews.length === 0) return;

    setUploading(true);
    setError(null);

    try {
      for (let i = 0; i < previews.length; i++) {
        const file = previews[i];

        // Set first image as primary if it's the only one
        const setAsPrimary = i === 0 && previews.length === 1;

        await itemsApi.uploadImage(itemId, file, setAsPrimary);

        setUploadProgress(prev => ({ ...prev, [file.name]: 100 }));
      }

      // Clear previews
      previews.forEach(file => URL.revokeObjectURL(file.preview));
      setPreviews([]);
      setUploadProgress({});

      // Notify parent
      if (onUploadComplete) {
        onUploadComplete();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const addImageUrl = async () => {
    if (!imageUrl.trim()) {
      setError('Please enter a valid image URL');
      return;
    }

    setUploading(true);
    setError(null);

    try {
      await itemsApi.addImageUrl(itemId, imageUrl.trim());

      // Clear URL input
      setImageUrl('');

      // Notify parent
      if (onUploadComplete) {
        onUploadComplete();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to add image URL');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Mode tabs */}
      <div className="flex gap-2 border-b border-gray-200 dark:border-gray-700">
        <button
          onClick={() => setUploadMode('file')}
          className={`px-4 py-2 font-medium transition-colors ${
            uploadMode === 'file'
              ? 'text-blue-600 dark:text-blue-400 border-b-2 border-blue-600 dark:border-blue-400'
              : 'text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-300'
          }`}
        >
          Upload File
        </button>
        <button
          onClick={() => setUploadMode('url')}
          className={`px-4 py-2 font-medium transition-colors ${
            uploadMode === 'url'
              ? 'text-blue-600 dark:text-blue-400 border-b-2 border-blue-600 dark:border-blue-400'
              : 'text-gray-500 dark:text-gray-400 hover:text-gray-700 dark:hover:text-gray-300'
          }`}
        >
          Add URL
        </button>
      </div>

      {/* File upload mode */}
      {uploadMode === 'file' && (
        <div
          {...getRootProps()}
          className={`
            border-2 border-dashed rounded-lg p-8 text-center cursor-pointer
            transition-colors duration-200
            ${isDragActive
              ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/20'
              : 'border-gray-300 dark:border-gray-600 hover:border-gray-400 dark:hover:border-gray-500'
            }
          `}
        >
          <input {...getInputProps()} />
          <Upload className="mx-auto h-12 w-12 text-gray-400 dark:text-gray-500 mb-4" />
          {isDragActive ? (
            <p className="text-blue-600 dark:text-blue-400 font-medium">
              Drop images here...
            </p>
          ) : (
            <div>
              <p className="text-gray-700 dark:text-gray-300 font-medium mb-2">
                Drag & drop images here, or click to browse
              </p>
              <p className="text-sm text-gray-500 dark:text-gray-400">
                Supports JPG, PNG, WebP (max {maxFiles} files, 10MB each)
              </p>
            </div>
          )}
        </div>
      )}

      {/* URL input mode */}
      {uploadMode === 'url' && (
        <div className="space-y-3">
          <div>
            <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
              Image URL
            </label>
            <input
              type="url"
              value={imageUrl}
              onChange={(e) => setImageUrl(e.target.value)}
              placeholder="https://example.com/image.jpg"
              className="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-400 dark:placeholder-gray-500 focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  addImageUrl();
                }
              }}
            />
          </div>
          <button
            onClick={addImageUrl}
            disabled={uploading || !imageUrl.trim()}
            className="w-full px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {uploading ? 'Adding...' : 'Add Image'}
          </button>
        </div>
      )}

      {/* Error message */}
      {error && (
        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4">
          <p className="text-sm text-red-800 dark:text-red-200">{error}</p>
        </div>
      )}

      {/* Preview grid */}
      {previews.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-3">
            <h4 className="font-medium text-gray-900 dark:text-gray-100">
              {previews.length} image{previews.length !== 1 ? 's' : ''} ready to upload
            </h4>
            <button
              onClick={uploadImages}
              disabled={uploading}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {uploading ? 'Uploading...' : 'Upload All'}
            </button>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
            {previews.map((file, index) => (
              <div key={file.name + index} className="relative group">
                <img
                  src={file.preview}
                  alt={`Preview ${index + 1}`}
                  className="w-full h-32 object-cover rounded-lg"
                />

                {/* Remove button */}
                {!uploading && (
                  <button
                    onClick={() => removePreview(index)}
                    className="absolute top-2 right-2 p-1 bg-red-600 text-white rounded-full opacity-0 group-hover:opacity-100 transition-opacity"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}

                {/* Upload progress */}
                {uploadProgress[file.name] !== undefined && (
                  <div className="absolute bottom-0 left-0 right-0 bg-black/50 px-2 py-1 rounded-b-lg">
                    <div className="h-1 bg-gray-300 rounded-full overflow-hidden">
                      <div
                        className="h-full bg-green-500 transition-all duration-300"
                        style={{ width: `${uploadProgress[file.name]}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
