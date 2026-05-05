from flask import Flask, render_template, request
import markdown
import analyzer

app = Flask(__name__)

@app.route('/', methods=['GET', 'POST'])
def index():
    result_html = None
    error_msg = None
    query = ""
    
    if request.method == 'POST':
        query = request.form.get('query', '').strip()
        if query:
            # analyzer를 통해 주식 분석 실행
            data = analyzer.analyze_stock(query)
            
            if 'error' in data:
                error_msg = data['error']
            else:
                # 마크다운 텍스트를 HTML로 변환하여 템플릿에 전달
                # 테이블 확장(tables) 기능을 포함시켜 마크다운 표가 깨지지 않게 합니다.
                md_text = data.get('md_content', '')
                result_html = markdown.markdown(md_text, extensions=['tables', 'fenced_code'])
        else:
            error_msg = "종목명 또는 종목코드를 입력해주세요."
            
    return render_template('index.html', result_html=result_html, error_msg=error_msg, query=query)

if __name__ == '__main__':
    # 디버그 모드로 실행하여 개발 편의성 도모
    app.run(debug=True, port=5000)
