import { useState, useRef, DragEvent } from 'react';
import { Upload, FileText, X, Loader2 } from 'lucide-react';
import { paperAPI } from '../lib/api';

interface FileUploadModalProps {
  isOpen: boolean;
  onClose: () => void;
  workspaceId: string;
  onUploadComplete: () => void;
  onError: (message: string) => void;
}

export default function FileUploadModal({ isOpen, onClose, workspaceId, onUploadComplete, onError }: FileUploadModalProps) {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!isOpen) return null;

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    setSelectedFiles(files);
  };

  const handleDragOver = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    const files = Array.from(e.dataTransfer.files || []);
    setSelectedFiles(files);
  };

  const removeFile = (index: number) => {
    setSelectedFiles(files => files.filter((_, i) => i !== index));
  };

  const handleUpload = async () => {
    if (selectedFiles.length === 0) {
      onError('请先选择PDF文件');
      return;
    }

    setIsUploading(true);

    try {
      const result = await paperAPI.upload(workspaceId, selectedFiles);

      if (result.failed_count > 0) {
        const errorMessages = result.errors.map(err => `${err.filename}: ${err.error}`).join('\n');
        onError(`上传完成，但有${result.failed_count}个文件失败:\n${errorMessages}`);
      } else {
        onError(`成功上传${result.uploaded_count}个文件`);
      }

      setSelectedFiles([]);
      onUploadComplete();
      onClose();
    } catch (error: any) {
      onError(`上传失败: ${error.message}`);
    } finally {
      setIsUploading(false);
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <div className="bg-white rounded-lg w-full max-w-xl mx-4 border border-neutral-200">
        <div className="px-6 py-4 border-b border-neutral-200 flex items-center justify-between">
          <h2 className="text-body font-semibold text-neutral-900">上传PDF论文</h2>
          <button
            onClick={onClose}
            className="text-neutral-500 hover:text-neutral-700 transition-colors"
            disabled={isUploading}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6">
          <div
            className="border-2 border-dashed border-neutral-300 rounded-lg p-8 text-center hover:border-primary-400 transition-colors cursor-pointer"
            onClick={() => fileInputRef.current?.click()}
            onDragOver={handleDragOver}
            onDrop={handleDrop}
          >
            <Upload className="w-10 h-10 text-neutral-400 mx-auto mb-4" />
            <h3 className="text-body font-semibold text-neutral-900 mb-2">拖拽PDF文件到此处</h3>
            <p className="text-small text-neutral-600 mb-4">或点击选择文件</p>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf"
              onChange={handleFileSelect}
              className="hidden"
            />
            <span className="px-4 py-2 bg-primary-500 text-white rounded-md text-small font-medium">
              选择文件
            </span>
          </div>

          {selectedFiles.length > 0 && (
            <div className="mt-4 max-h-64 overflow-y-auto">
              <h4 className="text-caption font-medium text-neutral-700 mb-3">已选择的文件 ({selectedFiles.length})</h4>
              <div className="space-y-2">
                {selectedFiles.map((file, index) => (
                  <div key={index} className="flex items-center justify-between bg-neutral-50 rounded-lg p-3">
                    <div className="flex items-center space-x-3">
                      <FileText className="w-4 h-4 text-neutral-600" />
                      <span className="text-caption text-neutral-700">{file.name}</span>
                      <span className="text-xs text-neutral-500">{formatFileSize(file.size)}</span>
                    </div>
                    <button
                      onClick={() => removeFile(index)}
                      className="text-neutral-500 hover:text-red-500 transition-colors"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="px-6 py-4 border-t border-neutral-200 flex items-center justify-between">
          <p className="text-caption text-neutral-500">PDF格式，最大50MB</p>
          <div className="flex items-center space-x-3">
            {isUploading && <Loader2 className="w-4 h-4 text-neutral-400 animate-spin" />}
            <button
              onClick={handleUpload}
              disabled={selectedFiles.length === 0 || isUploading}
              className="px-5 py-2 bg-primary-500 text-white rounded-md text-small font-medium hover:bg-primary-600 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              {isUploading ? '上传中...' : `上传 (${selectedFiles.length})`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
