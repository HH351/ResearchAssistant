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
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  if (!isOpen) return null;

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    setSelectedFiles(files);
  };

  const handleDragOver = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
  };

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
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
    <div className="fixed inset-0 bg-black/80 backdrop-blur-sm flex items-center justify-center z-50">
      <div className="bg-dark-surface rounded-2xl w-full max-w-lg mx-4 border border-dark-border-subtle shadow-dark-xl overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-dark-border-subtle flex items-center justify-between">
          <h2 className="text-sm font-semibold text-zinc-100">上传PDF论文</h2>
          <button
            onClick={onClose}
            className="p-1.5 text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover rounded-lg transition-all duration-200"
            disabled={isUploading}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6">
          <div
            className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all duration-300 ${
              isDragging
                ? 'border-accent-blue bg-accent-blue/5'
                : 'border-dark-border-default hover:border-dark-border-accent bg-dark-base'
            }`}
            onClick={() => fileInputRef.current?.click()}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
          >
            <div className={`w-12 h-12 rounded-xl mx-auto mb-4 flex items-center justify-center transition-colors ${
              isDragging ? 'bg-accent-blue/20' : 'bg-dark-elevated'
            }`}>
              <Upload className={`w-5 h-5 transition-colors ${isDragging ? 'text-accent-blue' : 'text-zinc-500'}`} />
            </div>
            <h3 className="text-sm font-medium text-zinc-200 mb-1">拖拽PDF文件到此处</h3>
            <p className="text-xs text-zinc-600 mb-4">或点击选择文件</p>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf"
              onChange={handleFileSelect}
              className="hidden"
            />
            <span className="inline-block px-4 py-2 bg-accent-blue text-white rounded-lg text-xs font-medium hover:bg-blue-600 transition-colors">
              选择文件
            </span>
          </div>

          {/* Selected files list */}
          {selectedFiles.length > 0 && (
            <div className="mt-5">
              <h4 className="text-xs font-medium text-zinc-500 mb-3">
                已选择 {selectedFiles.length} 个文件
              </h4>
              <div className="space-y-2 max-h-48 overflow-y-auto">
                {selectedFiles.map((file, index) => (
                  <div
                    key={index}
                    className="flex items-center justify-between bg-dark-elevated rounded-lg p-3 border border-dark-border-subtle group"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-8 h-8 rounded-lg bg-accent-blue/10 flex items-center justify-center shrink-0">
                        <FileText className="w-4 h-4 text-accent-blue" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-xs font-medium text-zinc-200 truncate">{file.name}</p>
                        <p className="text-xs text-zinc-600">{formatFileSize(file.size)}</p>
                      </div>
                    </div>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        removeFile(index);
                      }}
                      className="p-1.5 text-zinc-600 hover:text-red-400 hover:bg-red-500/10 rounded-lg opacity-0 group-hover:opacity-100 transition-all duration-200"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-dark-border-subtle flex items-center justify-between bg-dark-base/50">
          <p className="text-xs text-zinc-600">PDF格式，最大50MB</p>
          <div className="flex items-center gap-3">
            <button
              onClick={onClose}
              disabled={isUploading}
              className="px-4 py-2 text-xs font-medium text-zinc-400 hover:text-zinc-200 transition-colors"
            >
              取消
            </button>
            <button
              onClick={handleUpload}
              disabled={selectedFiles.length === 0 || isUploading}
              className="px-5 py-2 bg-accent-blue text-white rounded-lg text-xs font-medium hover:bg-blue-600 disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2 transition-all duration-200"
            >
              {isUploading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              {isUploading ? '上传中...' : `上传 (${selectedFiles.length})`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
