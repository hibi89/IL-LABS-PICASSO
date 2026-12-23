# RuleLens R4 · 배포 전 구성과 권리 검토
2026-12-23 · 자체 대조. 법적 보증 또는 독립 감사 승인이 아니다.

- 배포 후보는 Windows 11 Pro x64와 별도 설치된 Microsoft Visual C++ v14 x64를 요구한다. 기존 MSI에 있던 VCRUNTIME140.dll, ucrtbase.dll, api-ms-win-core / crt 계열 42개를 새 MSI에서 제외했다. [Microsoft 재배포](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files?view=msvc-170)와 [UCRT 배포](https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment?view=msvc-170) 참고. Windows 11의 시스템 UCRT와 조직이 관리하는 VC 런타임을 사용한다. 단독 DLL을 배포하거나 설치하지 않는다. 미설치 장비는 미시험.
- [PyInstaller 라이선스](https://pyinstaller.org/en/stable/license.html)의 상업 번들 예외를 검토했다. PyInstaller 수정본 자체를 판매하지 않는다. [SQLite](https://www.sqlite.org/copyright.html) 원본의 공개 조건과 타 모듈을 구분한다. 18개 버전 명세의 고지명, Python·Tcl/Tk·OpenSSL·글꼴 등 고지와 출처 파일 지문을 licences.json에 연결했다. 빌드용 패키지도 포함된 목록이며 전이 의존성의 모든 법적 의무 이행을 증명하지 않는다.
- [Pretendard](https://github.com/orioncactus/pretendard) 번들 OFL 1.1 고지 원문과 정적 자산 대조. 글꼴을 별도로 판매하지 않는다. 프로그램·영상 편집본의 글꼴과 자체 Prism SVG 파일 동일. 샘플은 합성 규정이다. 상표 등록·비침해 보증은 하지 않는다.
- [OpenAI 서비스 약관](https://openai.com/policies/service-terms/)의 Voice conversations 조항은 대화 음성에 관한 것이다. 별도 Sound 생성 파일에 대한 판매 광고 허용을 이 규정만으로 판정하지 않았다. 원본은 내부 보관, R4 영상은 모든 음성·음악 트랙 삭제 후 기존 화면 자막만 유지했다. 900프레임을 양쪽 모두 디코딩해 동일성을 확인했다.
- 한 법인 내부 업무용 사용 조건과 공급자 권한, 소스 제공·독점·재판매, 판매가와 세금 표기는 승인 전이다. 신청 회사의 원문 사용권과 명부 관리는 도입 전 확인한다. 고객 자료를 영업 화면과 시험에 쓰지 않는다. 등록 전 별도 권리·편집기 검토가 남았다.
