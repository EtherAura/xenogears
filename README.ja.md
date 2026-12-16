[English](README.md) | 日本語

<div align="center">

# ゼノギアスの逆コンパイル

**ゲームを後世に残す。1 バイトたがわず組み直す。**

[![Tool checks](https://github.com/EtherAura/xenogears/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/EtherAura/xenogears/actions/workflows/ci.yml)
[![CodeQL](https://github.com/EtherAura/xenogears/actions/workflows/codeql.yml/badge.svg)](https://github.com/EtherAura/xenogears/actions/workflows/codeql.yml)
[![GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue)](LICENSE)
![US and JP](https://img.shields.io/badge/retail-US%20%2B%20JP-627eaa)
[![Listed on Reversed with AI](https://reversedwithai.com/badge.svg)](https://reversedwithai.com/p/xenogears-native-pc-port-from-matching-decomp-claude)

PlayStation 版ゼノギアスのマッチング逆コンパイル（ビルドすると製品版と 1 バイト単位で一致する逆コンパイル）です。北米版と日本版で C のソースを共有しています。非公式のゲーム保存活動 **-Project Exodus-** の一部です。

[**ウェブサイト**](https://exodus.agartha.digital/) · [**手持ちのディスクからビルド**](docs/Building-ja.md) · [**マッチングガイド**](docs/Matching-ja.md) · [**ネイティブ移植版**](https://github.com/EtherAura/xenogears-pc) · [**開発に参加**](CONTRIBUTING.ja.md)

![手持ちのディスクから、抽出と再ビルドを経て、製品版とのバイト単位の比較に至るまでの流れ](docs/img/matching.svg)
</div>

**ディスクはご自身でご用意ください。** ゲームデータは含まれていません。本プロジェクトはディスクのコピー保護を回避しません。GitHub の CI ではツールと設定を検査し、製品版との一致はお手元のディスクイメージを使ってローカルで検査します。

**製品版と一致するゲーム。** このコードからは、製品版と一致するゲームを再ビルドできます。北米版と日本版のどちらも、製品版の 25 個のコードモジュールすべてを 1 バイト単位で再ビルドできます。元のゲームでも手書きのアセンブリだったルーチン（ソニーの PSY-Q ライブラリのルーチンと、ゲーム自身の GTE 描画ループ、LZSS 展開ルーチン、いくつかの補助関数）はアセンブリのまま残し、ビルド時にお手元のディスクから取り出します。それらのルーチンとそれぞれの根拠は [config/handwritten.yaml](config/handwritten.yaml) にまとめてあります。お手元のディスクでご自身で一致を確認するには、[手持ちのディスクからビルド](docs/Building-ja.md)の手順に従ってください。`ninja` がすべてのモジュールを再ビルドし、それぞれを製品版と照合します。

<a id="original-work"></a>
**独自の成果物。** 本プロジェクトは、クリーンルーム方式で進めている独立した逆コンパイルプロジェクトです。ほかのゼノギアスの逆コンパイルプロジェクトをフォークしたことも、そこからコードをコピーしたこともありません。C のコードは、製品版のプログラムの機械語をもとに、AI（Claude）の支援を受けて書きました。関数は、コンパイルして製品版と同じバイト列になったときにだけ一致とみなします。ほかのプロジェクト、ハードウェアの資料、エミュレーターは、事実を調べるためだけに参照しました（アドレス、どのコンパイラーでファイルがビルドされたか、ハードウェアがどう動くか）。関数名は、同じコードに名前を付けている場合、yaz0r 氏の [Noah](https://github.com/yaz0r/Noah) に合わせています。ツールと参照先は[ツールと謝辞](docs/Tooling-ja.md)に記載しています。

**ビルド環境。** 公開しているビルドガイドは Linux x86-64 向けです。FreeBSD 15.1 amd64 でも、互換性のための修正をローカルで加えたテストで、どちらの版も製品版の 25 個のコードモジュールすべてを再ビルドし、検証できました。

[ツールと謝辞](docs/Tooling-ja.md) · [セキュリティ](SECURITY.ja.md) · [行動規範](CODE_OF_CONDUCT.ja.md) · [ディスカッション](https://github.com/EtherAura/xenogears/discussions)

<sub>本プロジェクトの成果物: GPL-3.0 以降。Xenogears © Square Enix。非公式であり、権利者とは関係ありません。</sub>
