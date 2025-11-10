import { useEffect, useState } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Lightbulb, User, Bot, Save } from 'lucide-react';
import { supabase } from '../lib/supabase';
import { useAuth } from '../contexts/AuthContext';
import { Paper } from '../types';

export default function IdeaCreatePage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  
  const paperId = searchParams.get('paper');
  const workspaceId = searchParams.get('workspace');
  
  const [paper, setPaper] = useState<Paper | null>(null);
  const [aiOpinion, setAiOpinion] = useState('');
  const [discussion, setDiscussion] = useState<any[]>([]);
  const [userMessage, setUserMessage] = useState('');
  const [loading, setLoading] = useState(false);
  
  const [methodology, setMethodology] = useState({
    research_question: '',
    hypothesis: '',
    method: '',
    expected_results: '',
    technical_route: '',
  });

  const [noveltyResults, setNoveltyResults] = useState<any>(null);

  useEffect(() => {
    if (paperId) {
      loadPaper();
      loadAiOpinion();
    }
  }, [paperId]);

  const loadPaper = async () => {
    try {
      const { data, error } = await supabase
        .from('papers')
        .select('*')
        .eq('id', paperId)
        .maybeSingle();

      if (error) throw error;
      setPaper(data);
    } catch (error) {
      console.error('Error loading paper:', error);
    }
  };

  const loadAiOpinion = async () => {
    try {
      const { data, error } = await supabase.functions.invoke('ai-idea-collaborator', {
        body: {
          paper_id: paperId,
          trigger: 'manual',
        },
      });

      if (error) throw error;
      setAiOpinion(data?.data?.ai_opinion || '');
      setDiscussion([
        {
          role: 'ai',
          content: data?.data?.ai_opinion || '',
          timestamp: new Date().toISOString(),
        },
      ]);
    } catch (error) {
      console.error('Error loading AI opinion:', error);
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!userMessage.trim()) return;

    const newMessage = {
      role: 'user',
      content: userMessage,
      timestamp: new Date().toISOString(),
    };

    setDiscussion([...discussion, newMessage]);
    setUserMessage('');

    // TODO: 发送给LLM获取回复
    setTimeout(() => {
      const aiResponse = {
        role: 'ai',
        content: '这是一个很好的观点！让我们深入探讨一下...',
        timestamp: new Date().toISOString(),
      };
      setDiscussion((prev) => [...prev, aiResponse]);
    }, 1000);
  };

  const handleNoveltyCheck = async () => {
    setLoading(true);
    try {
      const { data, error } = await supabase.functions.invoke('novelty-check', {
        body: { methodology_draft: methodology },
      });

      if (error) throw error;
      setNoveltyResults(data?.data);
    } catch (error) {
      console.error('Error checking novelty:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveIdea = async () => {
    try {
      const { data, error } = await supabase
        .from('idea_cards')
        .insert([
          {
            workspace_id: workspaceId,
            paper_id: paperId,
            user_id: user?.id,
            title: methodology.research_question || '未命名Idea',
            status: 'todo',
            discussion_messages: discussion,
            methodology_draft: methodology,
            novelty_check_results: noveltyResults || {},
          },
        ])
        .select()
        .maybeSingle();

      if (error) throw error;
      if (data) {
        navigate(`/ideas/${data.id}`);
      }
    } catch (error) {
      console.error('Error saving idea:', error);
    }
  };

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
        <div>
          <div className="text-caption text-neutral-500">AI协同Idea生成</div>
          <div className="text-small font-semibold text-neutral-900">
            {paper?.title.substring(0, 50)}...
          </div>
        </div>
      </nav>

      <div className="max-w-7xl mx-auto p-6">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* 左侧：AI对话区 */}
          <div className="lg:col-span-2">
            <div className="bg-white rounded-lg shadow-sm border border-neutral-200 h-[calc(100vh-200px)] flex flex-col">
              {/* 对话标题 */}
              <div className="border-b border-neutral-200 px-6 py-4">
                <h2 className="text-title-s font-semibold text-neutral-900">探讨对话</h2>
              </div>

              {/* 对话历史 */}
              <div className="flex-1 overflow-y-auto p-6 space-y-4">
                {discussion.map((msg, idx) => (
                  <div
                    key={idx}
                    className={`flex items-start space-x-3 ${
                      msg.role === 'user' ? 'flex-row-reverse space-x-reverse' : ''
                    }`}
                  >
                    <div
                      className={`w-10 h-10 rounded-full flex items-center justify-center shrink-0 ${
                        msg.role === 'ai'
                          ? 'bg-gradient-to-br from-primary-500 to-ai-accent'
                          : 'bg-neutral-200'
                      }`}
                    >
                      {msg.role === 'ai' ? (
                        <Bot className="w-5 h-5 text-white" />
                      ) : (
                        <User className="w-5 h-5 text-neutral-700" />
                      )}
                    </div>
                    <div
                      className={`max-w-[70%] rounded-2xl px-5 py-3 ${
                        msg.role === 'ai'
                          ? 'bg-ai-bg rounded-tl-sm'
                          : 'bg-neutral-100 rounded-tr-sm'
                      }`}
                    >
                      <p className="text-body leading-loose">{msg.content}</p>
                    </div>
                  </div>
                ))}
              </div>

              {/* 输入框 */}
              <div className="border-t border-neutral-200 p-4">
                <form onSubmit={handleSendMessage} className="flex space-x-2">
                  <input
                    type="text"
                    value={userMessage}
                    onChange={(e) => setUserMessage(e.target.value)}
                    placeholder="分享你的想法，或者反驳我的观点..."
                    className="flex-1 px-4 py-3 border border-neutral-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500"
                  />
                  <button
                    type="submit"
                    className="px-6 py-3 bg-primary-500 text-white rounded-lg font-medium hover:bg-primary-600"
                  >
                    发送
                  </button>
                </form>
              </div>
            </div>
          </div>

          {/* 右侧：方法论草稿板 */}
          <div className="lg:col-span-1">
            <div className="bg-white rounded-lg shadow-sm border border-neutral-200 p-6 space-y-6">
              <div className="flex items-center justify-between">
                <h2 className="text-body-l font-semibold text-neutral-900">方法论草稿板</h2>
                <Lightbulb className="w-5 h-5 text-warning-500" />
              </div>

              {/* 字段 */}
              <div className="space-y-4">
                <div>
                  <label className="block text-small font-semibold text-neutral-900 mb-2">
                    研究问题
                  </label>
                  <input
                    type="text"
                    value={methodology.research_question}
                    onChange={(e) =>
                      setMethodology({ ...methodology, research_question: e.target.value })
                    }
                    className="w-full px-3 py-2 border border-neutral-200 rounded-md text-small focus:outline-none focus:ring-2 focus:ring-primary-500"
                    placeholder="要解决的核心问题是什么？"
                  />
                </div>

                <div>
                  <label className="block text-small font-semibold text-neutral-900 mb-2">
                    核心假设
                  </label>
                  <textarea
                    value={methodology.hypothesis}
                    onChange={(e) =>
                      setMethodology({ ...methodology, hypothesis: e.target.value })
                    }
                    className="w-full px-3 py-2 border border-neutral-200 rounded-md text-small focus:outline-none focus:ring-2 focus:ring-primary-500 h-20 resize-none"
                    placeholder="您的假设是什么？"
                  />
                </div>

                <div>
                  <label className="block text-small font-semibold text-neutral-900 mb-2">
                    方法步骤
                  </label>
                  <textarea
                    value={methodology.method}
                    onChange={(e) =>
                      setMethodology({ ...methodology, method: e.target.value })
                    }
                    className="w-full px-3 py-2 border border-neutral-200 rounded-md text-small focus:outline-none focus:ring-2 focus:ring-primary-500 h-24 resize-none"
                    placeholder="如何验证假设？"
                  />
                </div>

                <div>
                  <label className="block text-small font-semibold text-neutral-900 mb-2">
                    预期结果
                  </label>
                  <textarea
                    value={methodology.expected_results}
                    onChange={(e) =>
                      setMethodology({ ...methodology, expected_results: e.target.value })
                    }
                    className="w-full px-3 py-2 border border-neutral-200 rounded-md text-small focus:outline-none focus:ring-2 focus:ring-primary-500 h-20 resize-none"
                    placeholder="期望获得什么成果？"
                  />
                </div>
              </div>

              {/* 查新按钮 */}
              <button
                onClick={handleNoveltyCheck}
                disabled={loading || !methodology.research_question}
                className="w-full px-4 py-2 bg-info-500 text-white rounded-md text-small font-medium hover:opacity-90 disabled:opacity-50"
              >
                {loading ? '查新中...' : '文献查新'}
              </button>

              {/* 查新结果 */}
              {noveltyResults && (
                <div className="bg-ai-bg border-l-4 border-ai-accent rounded-lg p-4">
                  <h3 className="text-small font-semibold text-neutral-900 mb-2">
                    新颖性评分: {(noveltyResults.novelty_score * 100).toFixed(0)}%
                  </h3>
                  <p className="text-caption text-neutral-700 mb-3">{noveltyResults.comments}</p>
                  <div className="text-caption text-neutral-500">
                    找到 {noveltyResults.total_found} 篇相关论文
                  </div>
                </div>
              )}

              {/* 保存按钮 */}
              <button
                onClick={handleSaveIdea}
                disabled={!methodology.research_question}
                className="w-full flex items-center justify-center space-x-2 px-4 py-3 bg-success-500 text-white rounded-md font-medium hover:opacity-90 disabled:opacity-50"
              >
                <Save className="w-4 h-4" />
                <span>保存为Idea卡片</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
