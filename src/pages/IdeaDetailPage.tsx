import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, FileText, CheckCircle } from 'lucide-react';
import { supabase } from '../lib/supabase';
import { IdeaCard } from '../types';

export default function IdeaDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  
  const [idea, setIdea] = useState<IdeaCard | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (id) {
      loadIdea();
    }
  }, [id]);

  const loadIdea = async () => {
    try {
      const { data, error } = await supabase
        .from('idea_cards')
        .select('*')
        .eq('id', id)
        .maybeSingle();

      if (error) throw error;
      setIdea(data);
    } catch (error) {
      console.error('Error loading idea:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-body text-neutral-700">加载中...</div>
      </div>
    );
  }

  if (!idea) {
    return (
      <div className="min-h-screen bg-neutral-50 flex items-center justify-center">
        <div className="text-body text-neutral-700">Idea未找到</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-neutral-50">
      {/* 导航栏 */}
      <nav className="bg-white border-b border-neutral-200 px-6 py-4 flex items-center space-x-4">
        <button
          onClick={() => navigate(-1)}
          className="text-neutral-700 hover:text-neutral-900"
        >
          <ArrowLeft className="w-5 h-5" />
        </button>
        <div className="flex-1">
          <div className="text-caption text-neutral-500">Idea详情</div>
          <div className="text-small font-semibold text-neutral-900">{idea.title}</div>
        </div>
        <div className={`px-3 py-1 rounded-full text-caption font-medium ${
          idea.status === 'todo' ? 'bg-warning-500/20 text-warning-500' :
          idea.status === 'in-progress' ? 'bg-info-500/20 text-info-500' :
          'bg-success-500/20 text-success-500'
        }`}>
          {idea.status === 'todo' ? '待办' : idea.status === 'in-progress' ? '进行中' : '已完成'}
        </div>
      </nav>

      <div className="max-w-5xl mx-auto p-6 space-y-6">
        {/* 探讨记录 */}
        <div className="bg-white rounded-lg shadow-sm border border-neutral-200 p-8">
          <h2 className="text-title-s font-semibold text-neutral-900 mb-6">探讨记录</h2>
          <div className="space-y-4">
            {idea.discussion_messages?.map((msg: any, idx: number) => (
              <div
                key={idx}
                className={`p-4 rounded-lg ${
                  msg.role === 'ai' ? 'bg-ai-bg' : 'bg-neutral-50'
                }`}
              >
                <div className="text-caption text-neutral-500 mb-1">
                  {msg.role === 'ai' ? 'AI' : '用户'} · {new Date(msg.timestamp).toLocaleString('zh-CN')}
                </div>
                <p className="text-body text-neutral-900">{msg.content}</p>
              </div>
            ))}
          </div>
        </div>

        {/* 方法论草稿 */}
        <div className="bg-white rounded-lg shadow-sm border border-neutral-200 p-8">
          <h2 className="text-title-s font-semibold text-neutral-900 mb-6">方法论草稿</h2>
          <div className="space-y-6">
            {idea.methodology_draft?.research_question && (
              <div>
                <h3 className="text-body font-semibold text-neutral-900 mb-2">研究问题</h3>
                <p className="text-body text-neutral-700">{idea.methodology_draft.research_question}</p>
              </div>
            )}
            {idea.methodology_draft?.hypothesis && (
              <div>
                <h3 className="text-body font-semibold text-neutral-900 mb-2">核心假设</h3>
                <p className="text-body text-neutral-700">{idea.methodology_draft.hypothesis}</p>
              </div>
            )}
            {idea.methodology_draft?.method && (
              <div>
                <h3 className="text-body font-semibold text-neutral-900 mb-2">方法步骤</h3>
                <p className="text-body text-neutral-700 whitespace-pre-wrap">{idea.methodology_draft.method}</p>
              </div>
            )}
            {idea.methodology_draft?.expected_results && (
              <div>
                <h3 className="text-body font-semibold text-neutral-900 mb-2">预期结果</h3>
                <p className="text-body text-neutral-700">{idea.methodology_draft.expected_results}</p>
              </div>
            )}
          </div>
        </div>

        {/* 查新结果 */}
        {idea.novelty_check_results && Object.keys(idea.novelty_check_results).length > 0 && (
          <div className="bg-white rounded-lg shadow-sm border border-neutral-200 p-8">
            <h2 className="text-title-s font-semibold text-neutral-900 mb-6">文献查新结果</h2>
            <div className="bg-ai-bg border-l-4 border-ai-accent rounded-lg p-6 mb-6">
              <div className="flex items-center space-x-3 mb-3">
                <CheckCircle className="w-6 h-6 text-success-500" />
                <h3 className="text-body-l font-semibold text-neutral-900">
                  新颖性评分: {(idea.novelty_check_results.novelty_score * 100).toFixed(0)}%
                </h3>
              </div>
              <p className="text-body text-neutral-700">{idea.novelty_check_results.comments}</p>
            </div>
            
            {idea.novelty_check_results.related_papers?.length > 0 && (
              <div>
                <h3 className="text-body font-semibold text-neutral-900 mb-4">
                  相关论文 ({idea.novelty_check_results.related_papers.length}篇)
                </h3>
                <div className="space-y-3">
                  {idea.novelty_check_results.related_papers.map((paper: any, idx: number) => (
                    <div key={idx} className="border border-neutral-200 rounded-lg p-4">
                      <h4 className="text-body font-medium text-neutral-900 mb-1">{paper.title}</h4>
                      <div className="text-caption text-neutral-500">
                        {paper.authors} · {paper.year} · {paper.venue}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
