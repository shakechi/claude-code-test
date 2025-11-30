import streamlit as st
import requests
import pandas as pd
from dotenv import load_dotenv
import os

# .envファイルから環境変数を読み込み
load_dotenv()

st.title("国内の経済指標")

# APIキーの取得
ESTAT_APP_ID = os.getenv("ESTAT_APP_ID")

# エラーハンドリング用の情報表示エリア
st.markdown("---")
st.subheader("消費者物価指数（CPI）- 直近12ヶ月")

# APIキーの確認
if not ESTAT_APP_ID:
    st.error("""
    ⚠️ **エラー: APIキーが設定されていません**

    **原因:**
    - `.env`ファイルが存在しない、または`ESTAT_APP_ID`が設定されていません

    **解決方法:**
    1. プロジェクトルートに`.env`ファイルを作成
    2. 以下の内容を記入:
    ```
    ESTAT_APP_ID=your_actual_app_id
    ```
    3. ダッシュボードを再起動
    """)
    st.stop()

# e-Stat APIから消費者物価指数データを取得
def fetch_cpi_data():
    """
    e-Stat APIから消費者物価指数（総合指数）のデータを取得
    政府統計コード: 00200573 (消費者物価指数)
    """
    try:
        # まず統計表リストを取得して、最新の統計表IDを見つける
        list_url = "https://api.e-stat.go.jp/rest/3.0/app/json/getStatsList"
        list_params = {
            "appId": ESTAT_APP_ID,
            "statsCode": "00200573",  # 政府統計コード
            "limit": 100,  # より多くの統計表を取得
        }

        with st.spinner("統計表リストを取得中..."):
            list_response = requests.get(list_url, params=list_params, timeout=30)

            if list_response.status_code != 200:
                st.error(f"統計表リスト取得エラー: {list_response.status_code}")
                return None

            try:
                list_data = list_response.json()
            except ValueError:
                st.error("統計表リストのJSON解析エラー")
                return None

            # 統計表IDを抽出
            stats_list = []
            if "GET_STATS_LIST" in list_data and "DATALIST_INF" in list_data["GET_STATS_LIST"]:
                datalist_inf = list_data["GET_STATS_LIST"]["DATALIST_INF"]
                if "TABLE_INF" in datalist_inf:
                    table_inf = datalist_inf["TABLE_INF"]
                    if not isinstance(table_inf, list):
                        table_inf = [table_inf]

                    for table in table_inf:
                        stats_list.append({
                            "id": table.get("@id"),
                            "title": table.get("TITLE", {}).get("$", "不明"),
                            "updated": table.get("@updated", "不明")
                        })

            if not stats_list:
                st.error("""
                ⚠️ **エラー: 統計表が見つかりません**

                **原因:**
                - 政府統計コード 00200573 に対応する統計表が見つかりませんでした

                **解決方法:**
                1. [e-Stat](https://www.e-stat.go.jp/) で「消費者物価指数」を検索
                2. 最新の統計表を確認
                3. 統計表IDを直接指定

                **デバッグ情報:**
                """)
                st.json(list_data)
                return None

            # 最新の統計表IDを使用
            latest_stats = stats_list[0]
            stats_data_id = latest_stats["id"]

            st.info(f"""
            📋 **取得した統計表:**
            - タイトル: {latest_stats['title']}
            - 統計表ID: {stats_data_id}
            - 更新日: {latest_stats['updated']}
            """)

        # getStatsData APIを使用して実際のデータを取得
        base_url = "https://api.e-stat.go.jp/rest/3.0/app/json/getStatsData"
        params = {
            "appId": ESTAT_APP_ID,
            "statsDataId": stats_data_id,
            "metaGetFlg": "Y",
            "cntGetFlg": "N",
            "sectionHeaderFlg": "1",
        }

        with st.spinner("e-Stat APIからデータを取得中..."):
            response = requests.get(base_url, params=params, timeout=30)

            # HTTPエラーチェック
            if response.status_code == 401:
                st.error("""
                ⚠️ **エラー: 認証に失敗しました (401 Unauthorized)**

                **原因:**
                - APIキーが無効または間違っています

                **解決方法:**
                1. e-Stat APIのマイページでAPIキーを確認
                2. `.env`ファイルの`ESTAT_APP_ID`が正しいか確認
                3. APIキーに余分なスペースや改行が含まれていないか確認
                """)
                return None

            if response.status_code == 403:
                st.error("""
                ⚠️ **エラー: アクセスが拒否されました (403 Forbidden)**

                **原因:**
                - APIキーが無効化されている
                - API利用制限に達している

                **解決方法:**
                1. e-Stat APIのマイページでAPIキーのステータスを確認
                2. 利用制限を確認（1日あたりの上限など）
                """)
                return None

            if response.status_code != 200:
                st.error(f"""
                ⚠️ **エラー: HTTPエラー {response.status_code}**

                **原因:**
                - サーバーエラーまたはネットワークエラー

                **解決方法:**
                1. しばらく時間をおいて再試行
                2. インターネット接続を確認

                **詳細:** {response.text[:500]}
                """)
                return None

            # JSONパース
            try:
                data = response.json()
            except ValueError as e:
                st.error(f"""
                ⚠️ **エラー: JSONパースエラー**

                **原因:**
                - APIからの応答が正しいJSON形式ではありません

                **詳細:** {str(e)}

                **応答内容:** {response.text[:500]}
                """)
                return None

            # APIからのエラーメッセージをチェック
            if "GET_STATS_DATA" in data:
                result = data["GET_STATS_DATA"].get("RESULT")
                if result:
                    status = result.get("STATUS")
                    error_msg = result.get("ERROR_MSG", "")

                    # STATUS が 0 または 1 なら成功（1は「正常に終了しました」）
                    if status not in ["0", "1", 0, 1]:
                        st.error(f"""
                        ⚠️ **エラー: e-Stat API エラー**

                        **エラーメッセージ:** {error_msg}
                        **ステータスコード:** {status}

                        **原因:**
                        - 統計表ID（{stats_data_id}）が無効、または該当データが存在しない可能性があります
                        - パラメータの指定に誤りがある可能性があります

                        **解決方法:**
                        1. 統計表IDが正しいか確認
                        2. [e-Stat API仕様書](https://www.e-stat.go.jp/api/api-info/api-spec)を参照

                        **デバッグ情報:**
                        - 統計表ID: {stats_data_id}
                        - リクエストパラメータ: {params}
                        """)
                        return None

                # データの存在確認
                if "STATISTICAL_DATA" not in data["GET_STATS_DATA"]:
                    st.error("""
                    ⚠️ **エラー: データが見つかりません**

                    **原因:**
                    - 指定した統計表にデータが存在しないか、データ構造が想定と異なります

                    **解決方法:**
                    1. 統計表ID（00200573）が消費者物価指数の正しいIDか確認
                    2. e-Statのウェブサイトで該当統計表を確認
                    """)
                    st.json(data)  # デバッグ用にレスポンス全体を表示
                    return None

                # データをパース
                try:
                    stat_data = data["GET_STATS_DATA"]["STATISTICAL_DATA"]

                    # まずデータ構造全体を確認（デバッグ用）
                    st.info("📊 **データ構造を解析中...**")

                    # データが存在するか確認
                    if "DATA_INF" not in stat_data:
                        st.error("""
                        ⚠️ **エラー: DATA_INFが見つかりません**

                        **原因:**
                        - APIレスポンスにDATA_INFセクションがありません

                        **解決方法:**
                        1. 以下のデバッグ情報でデータ構造を確認
                        2. 統計表IDが正しいか確認
                        3. この統計表にはデータが含まれていない可能性があります
                        """)
                        st.write("**利用可能なキー:**", list(stat_data.keys()))
                        st.json(stat_data)
                        return None

                    data_inf = stat_data["DATA_INF"]

                    if "VALUE" not in data_inf:
                        st.error("""
                        ⚠️ **エラー: VALUEデータが見つかりません**

                        **原因:**
                        - DATA_INFにVALUEセクションがありません

                        **解決方法:**
                        1. 以下のデータ構造を確認
                        2. フィルタパラメータ（cdCat01, cdTimeなど）の追加が必要な可能性があります
                        """)
                        st.write("**DATA_INFの構造:**", list(data_inf.keys()))
                        st.json(data_inf)
                        return None

                    # VALUEデータを取得
                    values = data_inf["VALUE"]
                    if not isinstance(values, list):
                        values = [values]

                    st.info(f"✅ {len(values)}件のデータを取得しました")

                    # データを整形
                    records = []
                    for item in values:
                        # 属性から値を取得
                        # @time: 時間軸、@cat01: 分類1、@area: 地域、@cat02: 分類2など
                        time_value = item.get('@time', '不明')
                        cat01 = item.get('@cat01', '')
                        cat02 = item.get('@cat02', '')
                        area = item.get('@area', '')
                        cpi_value = item.get('$', 0)

                        try:
                            cpi_float = float(cpi_value)
                        except (ValueError, TypeError):
                            continue  # 数値に変換できない場合はスキップ

                        records.append({
                            '時間軸': time_value,
                            'CPI指数': cpi_float,
                            '分類1': cat01,
                            '分類2': cat02,
                            '地域': area
                        })

                    if not records:
                        st.error("""
                        ⚠️ **エラー: 有効なデータが見つかりませんでした**

                        **原因:**
                        - データは取得できましたが、解析可能な形式ではありません

                        **解決方法:**
                        1. 以下のサンプルデータを確認
                        2. データ構造に応じてパラメータを調整
                        """)
                        st.write("**サンプルデータ（最初の5件）:**")
                        st.json(values[:5])
                        return None

                    df = pd.DataFrame(records)

                    # デバッグ: データ内容を確認
                    st.write(f"**取得したデータ数:** {len(df)}件")
                    if len(df) > 0:
                        st.write(f"**分類1の種類:** {df['分類1'].unique().tolist()[:10]}")
                        st.write(f"**分類2の種類:** {df['分類2'].unique().tolist()[:10]}")
                        st.write(f"**地域の種類:** {df['地域'].unique().tolist()[:10]}")
                        st.write(f"**時間軸の例:** {df['時間軸'].unique().tolist()[:10]}")

                    # フィルタリング: 総合指数（分類1='0001'）かつ全国（地域='00000'または最初の地域）
                    # 分類1='0001'は通常「総合」を示す
                    if len(df) > 0:
                        # 分類1で総合指数を探す（'0001'や'00'などが総合を示すことが多い）
                        if '0001' in df['分類1'].values:
                            df = df[df['分類1'] == '0001']
                            st.info("分類1='0001'（総合）のデータを使用")
                        else:
                            # 最初の分類を使用
                            first_cat = df['分類1'].iloc[0]
                            df = df[df['分類1'] == first_cat]
                            st.warning(f"分類1='{first_cat}'のデータを使用")

                        # 地域でフィルタ（全国または最初の地域）
                        if len(df['地域'].unique()) > 1:
                            # '00000'や'00'が全国を示すことが多い
                            if '00000' in df['地域'].values:
                                df = df[df['地域'] == '00000']
                                st.info("地域='00000'（全国）のデータを使用")
                            elif '00' in df['地域'].values:
                                df = df[df['地域'] == '00']
                                st.info("地域='00'（全国）のデータを使用")
                            else:
                                first_area = df['地域'].iloc[0]
                                df = df[df['地域'] == first_area]
                                st.info(f"地域='{first_area}'のデータを使用")

                    # 時間軸でソート
                    if '時間軸' in df.columns and len(df) > 0:
                        df = df.sort_values('時間軸')

                    # 直近12ヶ月のみ取得
                    df = df.tail(12).reset_index(drop=True)

                    st.write(f"**フィルタ後のデータ数:** {len(df)}件")

                    # データが空でないことを確認
                    if len(df) == 0:
                        st.error("""
                        ⚠️ **エラー: フィルタ後のデータが空です**

                        **原因:**
                        - データのフィルタリング後に有効なデータが残りませんでした

                        **解決方法:**
                        1. 元データを確認
                        2. フィルタ条件を調整
                        """)
                        st.write("**元のデータサンプル:**")
                        st.dataframe(pd.DataFrame(records).head(10))
                        return None

                    # 前月比を計算
                    df['前月比(%)'] = df['CPI指数'].pct_change() * 100
                    df['前月比(%)'] = df['前月比(%)'].fillna(0).round(2)

                    # 列を整理
                    df = df[['時間軸', 'CPI指数', '前月比(%)']].rename(columns={'時間軸': '年月'})

                    st.success(f"✅ e-Stat APIから実データを取得しました（{len(df)}件）")

                    return df

                except (KeyError, ValueError, TypeError) as e:
                    st.error(f"""
                    ⚠️ **エラー: データ解析エラー**

                    **原因:**
                    - APIレスポンスの解析中にエラーが発生しました

                    **詳細:** {str(e)}

                    **解決方法:**
                    1. 以下のデバッグ情報でデータ構造を確認
                    2. 統計表ID（00200573）が正しいか確認
                    3. 必要なフィルタパラメータを追加
                    """)
                    st.write("**完全なレスポンス:**")
                    st.json(data)
                    return None

    except requests.exceptions.Timeout:
        st.error("""
        ⚠️ **エラー: タイムアウト**

        **原因:**
        - APIサーバーへの接続がタイムアウトしました

        **解決方法:**
        1. インターネット接続を確認
        2. しばらく時間をおいて再試行
        """)
        return None

    except requests.exceptions.ConnectionError:
        st.error("""
        ⚠️ **エラー: 接続エラー**

        **原因:**
        - インターネット接続が切れているか、APIサーバーに到達できません

        **解決方法:**
        1. インターネット接続を確認
        2. ファイアウォール設定を確認
        3. VPN接続を確認（使用している場合）
        """)
        return None

    except Exception as e:
        st.error(f"""
        ⚠️ **予期しないエラーが発生しました**

        **エラー内容:** {str(e)}

        **解決方法:**
        1. エラーメッセージを確認
        2. 問題が解決しない場合は、開発者に連絡してください
        """)
        return None

# データ取得と表示
df = fetch_cpi_data()

if df is not None:
    # データテーブル表示
    st.dataframe(df, use_container_width=True)

    # グラフ表示（Y軸の範囲を調整）
    import altair as alt

    # データの最大値・最小値を取得
    min_value = df['CPI指数'].min()
    max_value = df['CPI指数'].max()

    # 範囲を少し広げる（データの範囲の10%余裕を持たせる）
    data_range = max_value - min_value
    margin = data_range * 0.1 if data_range > 0 else 1
    y_min = min_value - margin
    y_max = max_value + margin

    # Altairでカスタムグラフを作成
    chart = alt.Chart(df.reset_index()).mark_line(point=True).encode(
        x=alt.X('年月:N', title='年月', axis=alt.Axis(labelAngle=-45)),
        y=alt.Y('CPI指数:Q',
                title='消費者物価指数',
                scale=alt.Scale(domain=[y_min, y_max])),
        tooltip=['年月', 'CPI指数', '前月比(%)']
    ).properties(
        height=400
    )

    st.altair_chart(chart, use_container_width=True)

    # 統計情報
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("最新指数", f"{df['CPI指数'].iloc[-1]:.1f}")
    with col2:
        st.metric("前月比", f"{df['前月比(%)'].iloc[-1]:+.1f}%")
    with col3:
        change = df['CPI指数'].iloc[-1] - df['CPI指数'].iloc[0]
        st.metric("12ヶ月変化", f"{change:+.1f}ポイント")
