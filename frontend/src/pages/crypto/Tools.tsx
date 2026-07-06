import React, { useState } from 'react';
import { GlassCard, GlassCardHeader, GlassCardTitle, GlassCardContent } from '@/components/ui/glass-card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { toast } from 'sonner';
import { Copy, Key, Hash, Fingerprint, Shuffle } from 'lucide-react';
import { cryptoToolsApi } from '@/services/api';
import { copyToClipboard } from '@/lib/clipboard';

type ToolTab = 'encrypt' | 'hash' | 'sign' | 'generate';

const Tools: React.FC = () => {
  const [activeTab, setActiveTab] = useState<ToolTab>('encrypt');

  // encrypt / decrypt
  const [plainText, setPlainText] = useState('');
  const [cipherText, setCipherText] = useState('');
  const [cryptoKey, setCryptoKey] = useState('');
  const [isCryptoLoading, setIsCryptoLoading] = useState(false);

  // hash
  const [hashInput, setHashInput] = useState('');
  const [hashResult, setHashResult] = useState('');
  const [isHashLoading, setIsHashLoading] = useState(false);

  // sign / verify
  const [signData, setSignData] = useState('');
  const [signKey, setSignKey] = useState('');
  const [signResult, setSignResult] = useState('');
  const [verifySignature, setVerifySignature] = useState('');
  const [verifyResult, setVerifyResult] = useState<boolean | null>(null);
  const [isSignLoading, setIsSignLoading] = useState(false);
  const [isVerifyLoading, setIsVerifyLoading] = useState(false);

  // generate
  const [generatedValue, setGeneratedValue] = useState('');
  const [tokenLength, setTokenLength] = useState<number | ''>(32);
  const [isHexToken, setIsHexToken] = useState(false);
  const [isGenerateLoading, setIsGenerateLoading] = useState(false);

  const handleCopy = async (text: string) => {
    const ok = await copyToClipboard(text);
    if (ok) toast.success('已复制到剪贴板');
    else toast.error('复制失败');
  };

  const handleEncrypt = async () => {
    if (!plainText || !cryptoKey) return;
    setIsCryptoLoading(true);
    try {
      const res = await cryptoToolsApi.encrypt({ plaintext: plainText, key: cryptoKey });
      setCipherText(res.ciphertext);
    } catch {
      toast.error('加密失败，请检查密钥格式');
    } finally {
      setIsCryptoLoading(false);
    }
  };

  const handleDecrypt = async () => {
    if (!cipherText || !cryptoKey) return;
    setIsCryptoLoading(true);
    try {
      const res = await cryptoToolsApi.decrypt({ ciphertext: cipherText, key: cryptoKey });
      setPlainText(res.plaintext);
    } catch {
      toast.error('解密失败，请检查密钥或密文');
    } finally {
      setIsCryptoLoading(false);
    }
  };

  const handleGenerateKey = async () => {
    const res = await cryptoToolsApi.generateKey();
    setCryptoKey(res.key);
    await handleCopy(res.key);
  };

  const handleHash = async () => {
    if (!hashInput) return;
    setIsHashLoading(true);
    try {
      const res = await cryptoToolsApi.hash({ data: hashInput });
      setHashResult(res.hash);
    } finally {
      setIsHashLoading(false);
    }
  };

  const handleSign = async () => {
    if (!signData || !signKey) return;
    setIsSignLoading(true);
    try {
      const res = await cryptoToolsApi.sign({ data: signData, key: signKey });
      setSignResult(res.signature);
    } finally {
      setIsSignLoading(false);
    }
  };

  const handleVerify = async () => {
    if (!signData || !signKey || !verifySignature) return;
    setIsVerifyLoading(true);
    try {
      const res = await cryptoToolsApi.verify({
        data: signData,
        key: signKey,
        signature: verifySignature,
      });
      setVerifyResult(res.valid);
    } finally {
      setIsVerifyLoading(false);
    }
  };

  const handleGenerateToken = async () => {
    setIsGenerateLoading(true);
    try {
      const res = await cryptoToolsApi.generateToken({
        length: tokenLength ? Number(tokenLength) : undefined,
        hex: isHexToken,
      });
      setGeneratedValue(res.token);
    } finally {
      setIsGenerateLoading(false);
    }
  };

  const handleGenerateKeyForGenerateTab = async () => {
    setIsGenerateLoading(true);
    try {
      const res = await cryptoToolsApi.generateKey();
      setGeneratedValue(res.key);
    } finally {
      setIsGenerateLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">加密工具箱</h1>
        <p className="text-sm text-muted-foreground mt-1">
          常用密码学工具，所有运算均在后端通过 SDK 执行。
        </p>
      </div>

      <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as ToolTab)}>
        <TabsList className="grid w-full grid-cols-4">
          <TabsTrigger value="encrypt">
            <Key className="h-4 w-4 mr-2" />
            加解密
          </TabsTrigger>
          <TabsTrigger value="hash">
            <Hash className="h-4 w-4 mr-2" />
            哈希
          </TabsTrigger>
          <TabsTrigger value="sign">
            <Fingerprint className="h-4 w-4 mr-2" />
            签名
          </TabsTrigger>
          <TabsTrigger value="generate">
            <Shuffle className="h-4 w-4 mr-2" />
            生成器
          </TabsTrigger>
        </TabsList>

        <TabsContent value="encrypt" className="mt-4">
          <GlassCard>
            <GlassCardHeader>
              <GlassCardTitle>Fernet 对称加解密</GlassCardTitle>
            </GlassCardHeader>
            <GlassCardContent className="space-y-4">
              <div>
                <Label className="block mb-1.5">密钥</Label>
                <div className="flex gap-2">
                  <Input
                    data-testid="crypto-key-input"
                    value={cryptoKey}
                    onChange={(e) => setCryptoKey(e.target.value)}
                    placeholder="输入 Fernet 密钥或点击生成"
                    className="font-mono text-xs"
                  />
                  <Button type="button" variant="outline" onClick={handleGenerateKey}>
                    生成
                  </Button>
                </div>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <Label className="block mb-1.5">明文</Label>
                  <Textarea
                    data-testid="crypto-plaintext"
                    value={plainText}
                    onChange={(e) => setPlainText(e.target.value)}
                    rows={8}
                    placeholder="输入明文..."
                  />
                  <div className="flex gap-2 mt-2">
                    <Button onClick={handleEncrypt} disabled={isCryptoLoading || !plainText || !cryptoKey}>
                      {isCryptoLoading ? '加密中...' : '加密'}
                    </Button>
                  </div>
                </div>
                <div>
                  <Label className="block mb-1.5">密文</Label>
                  <Textarea
                    data-testid="crypto-ciphertext"
                    value={cipherText}
                    onChange={(e) => setCipherText(e.target.value)}
                    rows={8}
                    placeholder="输入密文..."
                    className="font-mono text-xs"
                  />
                  <div className="flex gap-2 mt-2">
                    <Button onClick={handleDecrypt} disabled={isCryptoLoading || !cipherText || !cryptoKey}>
                      {isCryptoLoading ? '解密中...' : '解密'}
                    </Button>
                    {cipherText && (
                      <Button variant="outline" size="icon" onClick={() => handleCopy(cipherText)}>
                        <Copy className="h-4 w-4" />
                      </Button>
                    )}
                  </div>
                </div>
              </div>
            </GlassCardContent>
          </GlassCard>
        </TabsContent>

        <TabsContent value="hash" className="mt-4">
          <GlassCard>
            <GlassCardHeader>
              <GlassCardTitle>SHA-256 哈希</GlassCardTitle>
            </GlassCardHeader>
            <GlassCardContent className="space-y-4">
              <div>
                <Label className="block mb-1.5">输入</Label>
                <Textarea
                  data-testid="crypto-hash-input"
                  value={hashInput}
                  onChange={(e) => setHashInput(e.target.value)}
                  rows={6}
                  placeholder="输入要哈希的字符串..."
                />
              </div>
              <Button onClick={handleHash} disabled={isHashLoading || !hashInput}>
                {isHashLoading ? '计算中...' : '计算哈希'}
              </Button>
              {hashResult && (
                <div className="flex items-center gap-2">
                  <Input data-testid="crypto-hash-result" value={hashResult} readOnly className="font-mono text-xs" />
                  <Button variant="outline" size="icon" onClick={() => handleCopy(hashResult)}>
                    <Copy className="h-4 w-4" />
                  </Button>
                </div>
              )}
            </GlassCardContent>
          </GlassCard>
        </TabsContent>

        <TabsContent value="sign" className="mt-4">
          <GlassCard>
            <GlassCardHeader>
              <GlassCardTitle>HMAC-SHA256 签名 / 验签</GlassCardTitle>
            </GlassCardHeader>
            <GlassCardContent className="space-y-4">
              <div>
                <Label className="block mb-1.5">密钥</Label>
                <Input
                  data-testid="crypto-sign-key"
                  value={signKey}
                  onChange={(e) => setSignKey(e.target.value)}
                  placeholder="输入签名密钥"
                />
              </div>
              <div>
                <Label className="block mb-1.5">数据</Label>
                <Textarea
                  data-testid="crypto-sign-data"
                  value={signData}
                  onChange={(e) => setSignData(e.target.value)}
                  rows={4}
                  placeholder="输入要签名的数据..."
                />
              </div>
              <Button onClick={handleSign} disabled={isSignLoading || !signData || !signKey}>
                {isSignLoading ? '签名中...' : '签名'}
              </Button>
              {signResult && (
                <div className="flex items-center gap-2">
                  <Input data-testid="crypto-sign-result" value={signResult} readOnly className="font-mono text-xs" />
                  <Button variant="outline" size="icon" onClick={() => handleCopy(signResult)}>
                    <Copy className="h-4 w-4" />
                  </Button>
                </div>
              )}
              <div className="border-t pt-4 space-y-4">
                <div>
                  <Label className="block mb-1.5">待验证签名</Label>
                  <Input
                    data-testid="crypto-verify-signature"
                    value={verifySignature}
                    onChange={(e) => setVerifySignature(e.target.value)}
                    placeholder="粘贴签名值"
                    className="font-mono text-xs"
                  />
                </div>
                <Button
                  onClick={handleVerify}
                  disabled={isVerifyLoading || !signData || !signKey || !verifySignature}
                >
                  {isVerifyLoading ? '验签中...' : '验签'}
                </Button>
                {verifyResult !== null && (
                  <div
                    className={`text-sm font-medium ${
                      verifyResult ? 'text-green-600' : 'text-red-600'
                    }`}
                  >
                    {verifyResult ? '签名有效' : '签名无效'}
                  </div>
                )}
              </div>
            </GlassCardContent>
          </GlassCard>
        </TabsContent>

        <TabsContent value="generate" className="mt-4">
          <GlassCard>
            <GlassCardHeader>
              <GlassCardTitle>随机生成器</GlassCardTitle>
            </GlassCardHeader>
            <GlassCardContent className="space-y-4">
              <div className="flex flex-wrap gap-4 items-end">
                <div>
                  <Label className="block mb-1.5">Token 字节长度</Label>
                  <Input
                    data-testid="crypto-token-length"
                    type="number"
                    min={1}
                    max={128}
                    value={tokenLength}
                    onChange={(e) => setTokenLength(e.target.value === '' ? '' : Number(e.target.value))}
                    className="w-32"
                  />
                </div>
                <div className="flex items-center gap-2 pb-2">
                  <input
                    id="hex-token"
                    type="checkbox"
                    checked={isHexToken}
                    onChange={(e) => setIsHexToken(e.target.checked)}
                  />
                  <Label htmlFor="hex-token">十六进制格式</Label>
                </div>
                <Button onClick={handleGenerateToken} disabled={isGenerateLoading}>
                  {isGenerateLoading ? '生成中...' : '生成 Token'}
                </Button>
                <Button variant="outline" onClick={handleGenerateKeyForGenerateTab} disabled={isGenerateLoading}>
                  生成 Fernet Key
                </Button>
              </div>
              {generatedValue && (
                <div className="flex items-center gap-2">
                  <Input data-testid="crypto-generated-value" value={generatedValue} readOnly className="font-mono text-xs" />
                  <Button variant="outline" size="icon" onClick={() => handleCopy(generatedValue)}>
                    <Copy className="h-4 w-4" />
                  </Button>
                </div>
              )}
            </GlassCardContent>
          </GlassCard>
        </TabsContent>
      </Tabs>
    </div>
  );
};

export default Tools;
