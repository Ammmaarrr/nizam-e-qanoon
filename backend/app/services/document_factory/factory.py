"""
Intelligent Document Factory
============================
Generates court-ready PDF documents using LaTeX backend with Jinja2 template injection.
Formatted per Pakistani Stamp Act 1899 requirements.

Supported documents:
  - Rental Agreement
  - Affidavit
  - Power of Attorney (General / Special)
  - Nikah Deed (Marriage Certificate)
  - Divorce Deed
  - Succession Certificate Application
  - Consumer Complaint
"""

import asyncio
import base64
import logging
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import settings

logger = logging.getLogger(__name__)


class DocumentFactory:
    def __init__(self):
        template_dir = Path(settings.LATEX_TEMPLATES_DIR)
        template_dir.mkdir(parents=True, exist_ok=True)

        self._jinja_env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(["tex"]),
            variable_start_string="<<",
            variable_end_string=">>",
            block_start_string="<%",
            block_end_string="%>",
            comment_start_string="<#",
            comment_end_string="#>",
        )
        self._ensure_templates()

    def _ensure_templates(self) -> None:
        """Write default LaTeX templates if they don't exist."""
        templates = {
            "rental_agreement.tex": RENTAL_AGREEMENT_TEMPLATE,
            "affidavit.tex": AFFIDAVIT_TEMPLATE,
            "power_of_attorney.tex": POWER_OF_ATTORNEY_TEMPLATE,
            "nikah_deed.tex": NIKAH_DEED_TEMPLATE,
        }
        for name, content in templates.items():
            path = Path(settings.LATEX_TEMPLATES_DIR) / name
            if not path.exists():
                path.write_text(content, encoding="utf-8")

    async def generate(
        self,
        template,  # DocumentTemplate model instance
        variables: Dict[str, Any],
        language: str = "en",
    ) -> Tuple[str, str]:
        """
        Generate PDF from template and variables.
        Returns (base64_pdf_string, filename).
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._generate_sync, template, variables, language)

    def _generate_sync(
        self,
        template,
        variables: Dict[str, Any],
        language: str,
    ) -> Tuple[str, str]:
        # Add metadata variables
        variables.setdefault("generation_date", datetime.now(timezone.utc).strftime("%B %d, %Y"))
        variables.setdefault("document_type_title", template.title_en)

        # Render LaTeX from Jinja2 template
        jinja_template_name = f"{template.document_type}.tex"
        try:
            jinja_tpl = self._jinja_env.get_template(jinja_template_name)
            latex_content = jinja_tpl.render(**variables)
        except Exception:
            # Fallback: use stored latex_template with simple replacement
            latex_content = template.latex_template
            for key, value in variables.items():
                latex_content = latex_content.replace(f"<<{key}>>", str(value))

        # Compile LaTeX to PDF
        pdf_bytes = self._compile_latex(latex_content)

        filename = f"{template.document_type}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.pdf"
        pdf_b64 = base64.b64encode(pdf_bytes).decode("utf-8")
        return pdf_b64, filename

    def _compile_latex(self, latex_content: str) -> bytes:
        """Compile LaTeX string to PDF using pdflatex."""
        with tempfile.TemporaryDirectory() as tmpdir:
            tex_file = Path(tmpdir) / "document.tex"
            tex_file.write_text(latex_content, encoding="utf-8")

            # Run pdflatex twice (for references)
            cmd = [settings.PDFLATEX_PATH, "-interaction=nonstopmode", str(tex_file)]
            for _ in range(2):
                result = subprocess.run(
                    cmd,
                    cwd=tmpdir,
                    capture_output=True,
                    timeout=30,
                )

            pdf_file = Path(tmpdir) / "document.pdf"
            if not pdf_file.exists():
                logger.error("pdflatex output:\n%s", result.stderr.decode("utf-8", errors="replace"))
                raise RuntimeError("PDF generation failed — pdflatex error. Check LaTeX installation.")

            return pdf_file.read_bytes()


# ── LaTeX Templates ────────────────────────────────────────────────────────────

RENTAL_AGREEMENT_TEMPLATE = r"""
\documentclass[12pt,a4paper]{article}
\usepackage[margin=2.5cm]{geometry}
\usepackage{fontenc}
\usepackage{inputenc}
\usepackage{parskip}
\usepackage{titlesec}
\usepackage{array}
\usepackage{booktabs}

\begin{document}

\begin{center}
{\LARGE \textbf{RENTAL AGREEMENT}}\\[0.3cm]
{\large On Stamp Paper of Rs. \textbf{<<stamp_value>>/-}}\\[0.1cm]
{\small (As per Stamp Act 1899, First Schedule)}\\[0.5cm]
\end{center}

\textbf{Date:} <<generation_date>>

\noindent This Rental Agreement (the ``Agreement'') is entered into on \textbf{<<agreement_date>>} by and between:

\textbf{LANDLORD:} <<landlord_name>>, son/daughter of <<landlord_father_name>>, CNIC No. <<landlord_cnic>>, resident of <<landlord_address>> (hereinafter referred to as ``Landlord'');

\textbf{AND}

\textbf{TENANT:} <<tenant_name>>, son/daughter of <<tenant_father_name>>, CNIC No. <<tenant_cnic>>, resident of <<tenant_address>> (hereinafter referred to as ``Tenant'').

\section*{PROPERTY DESCRIPTION}
The Landlord agrees to rent out the following property to the Tenant: <<property_address>>, consisting of <<property_description>>.

\section*{TERMS AND CONDITIONS}

\textbf{1. RENT:} The monthly rent shall be \textbf{Rs. <<monthly_rent>>/-} (Rupees <<monthly_rent_words>> only), payable on or before the <<payment_day>> of each month.

\textbf{2. SECURITY DEPOSIT:} The Tenant shall pay a security deposit of \textbf{Rs. <<security_deposit>>/-} (Rupees <<security_deposit_words>> only), refundable upon termination of this agreement subject to deductions for damages, if any.

\textbf{3. DURATION:} This agreement shall be valid for a period of \textbf{<<duration>>} commencing from \textbf{<<start_date>>} and ending on \textbf{<<end_date>>}.

\textbf{4. USE OF PREMISES:} The premises shall be used for \textbf{residential/commercial} purposes only. Any subletting requires prior written consent of the Landlord.

\textbf{5. UTILITIES:} Electricity, gas, water, and telephone charges shall be paid by the Tenant.

\textbf{6. MAINTENANCE:} Minor repairs (below Rs. 5,000/-) shall be the responsibility of the Tenant. Major structural repairs shall be borne by the Landlord.

\textbf{7. TERMINATION:} Either party may terminate this agreement with \textbf{one month's written notice}.

\textbf{8. APPLICABLE LAW:} This agreement is governed by the Transfer of Property Act 1882 and applicable provincial tenancy laws.

\vspace{2cm}

\noindent\begin{tabular}{p{7cm}p{7cm}}
\textbf{LANDLORD} & \textbf{TENANT}\\[1cm]
Signature: \underline{\hspace{4cm}} & Signature: \underline{\hspace{4cm}}\\[0.3cm]
Name: <<landlord_name>> & Name: <<tenant_name>>\\[0.3cm]
CNIC: <<landlord_cnic>> & CNIC: <<tenant_cnic>>\\[0.3cm]
Date: \underline{\hspace{4cm}} & Date: \underline{\hspace{4cm}}\\
\end{tabular}

\vspace{1cm}

\begin{center}
\textbf{WITNESSES:}\\[0.5cm]
\noindent\begin{tabular}{p{7cm}p{7cm}}
Witness 1 Signature: \underline{\hspace{3cm}} & Witness 2 Signature: \underline{\hspace{3cm}}\\[0.3cm]
Name: \underline{\hspace{4cm}} & Name: \underline{\hspace{4cm}}\\[0.3cm]
CNIC: \underline{\hspace{4cm}} & CNIC: \underline{\hspace{4cm}}\\
\end{tabular}
\end{center}

\vspace{1cm}
\noindent\small\textit{This document is prepared for reference only. Please have it verified by a qualified lawyer before use.
Generated by Nizam-e-Qanoon --- Pakistan's Intelligent Legal Infrastructure.}

\end{document}
"""

AFFIDAVIT_TEMPLATE = r"""
\documentclass[12pt,a4paper]{article}
\usepackage[margin=2.5cm]{geometry}
\usepackage{fontenc}
\usepackage{parskip}

\begin{document}

\begin{center}
{\LARGE \textbf{AFFIDAVIT}}\\[0.3cm]
{\large On Stamp Paper of Rs. \textbf{<<stamp_value>>/-}}\\[0.5cm]
\end{center}

\textbf{Date:} <<generation_date>>

I, \textbf{<<deponent_name>>}, son/daughter of \textbf{<<father_name>>}, aged \textbf{<<age>>} years, CNIC No. \textbf{<<cnic>>}, resident of \textbf{<<address>>}, do hereby solemnly affirm and declare as follows:

<<affidavit_statements>>

I further declare that the above statements are true and correct to the best of my knowledge and belief, and nothing has been concealed therefrom.

\vspace{2cm}

\noindent\begin{tabular}{p{7cm}p{7cm}}
\textbf{DEPONENT} & \\[1cm]
Signature: \underline{\hspace{4cm}} & \\[0.3cm]
Name: <<deponent_name>> & \\[0.3cm]
Date: \underline{\hspace{4cm}} & \\
\end{tabular}

\vspace{1cm}

\begin{center}
\textbf{SWORN BEFORE ME}\\[0.5cm]
Oath Commissioner/Notary Public\\[0.3cm]
Signature: \underline{\hspace{4cm}}\\[0.3cm]
Seal: \underline{\hspace{4cm}}\\[0.3cm]
Date: \underline{\hspace{4cm}}\\
\end{center}

\vspace{1cm}
\noindent\small\textit{Generated by Nizam-e-Qanoon. Verify with a qualified lawyer before submission.}

\end{document}
"""

POWER_OF_ATTORNEY_TEMPLATE = r"""
\documentclass[12pt,a4paper]{article}
\usepackage[margin=2.5cm]{geometry}
\usepackage{fontenc}
\usepackage{parskip}

\begin{document}

\begin{center}
{\LARGE \textbf{POWER OF ATTORNEY}}\\[0.3cm]
{\large (<<poa_type>>)}\\[0.2cm]
{\large On Stamp Paper of Rs. \textbf{<<stamp_value>>/-}}\\[0.5cm]
\end{center}

\textbf{Date:} <<generation_date>>

KNOW ALL PERSONS BY THESE PRESENTS that I, \textbf{<<principal_name>>}, son/daughter of \textbf{<<principal_father_name>>}, CNIC No. \textbf{<<principal_cnic>>}, resident of \textbf{<<principal_address>>} (hereinafter called the ``Principal''), do hereby appoint and constitute \textbf{<<attorney_name>>}, son/daughter of \textbf{<<attorney_father_name>>}, CNIC No. \textbf{<<attorney_cnic>>}, resident of \textbf{<<attorney_address>>} (hereinafter called the ``Attorney''), as my true and lawful attorney.

\section*{POWERS GRANTED}

<<powers_description>>

\section*{RATIFICATION}

I hereby ratify and confirm all acts, deeds, and things done by my said Attorney in pursuance of this Power of Attorney.

\section*{VALIDITY}
This Power of Attorney shall remain valid until <<validity_date>> unless revoked earlier in writing.

\vspace{2cm}

\noindent\begin{tabular}{p{7cm}p{7cm}}
\textbf{PRINCIPAL} & \textbf{ATTORNEY (Acceptance)}\\[1cm]
Signature: \underline{\hspace{4cm}} & Signature: \underline{\hspace{4cm}}\\[0.3cm]
Name: <<principal_name>> & Name: <<attorney_name>>\\[0.3cm]
CNIC: <<principal_cnic>> & CNIC: <<attorney_cnic>>\\[0.3cm]
Date: \underline{\hspace{4cm}} & Date: \underline{\hspace{4cm}}\\
\end{tabular}

\vspace{1cm}
\noindent\small\textit{Generated by Nizam-e-Qanoon. Registered per Registration Act 1908 if required.}

\end{document}
"""

NIKAH_DEED_TEMPLATE = r"""
\documentclass[12pt,a4paper]{article}
\usepackage[margin=2.5cm]{geometry}
\usepackage{fontenc}
\usepackage{parskip}

\begin{document}

\begin{center}
{\LARGE \textbf{NIKAH NAMA}}\\[0.2cm]
{\large (Marriage Certificate)}\\[0.3cm]
{\large On Stamp Paper of Rs. \textbf{<<stamp_value>>/-}}\\[0.5cm]
\end{center}

\textbf{Date:} <<nikah_date>>

\textbf{Bridegroom:} <<groom_name>>, son of <<groom_father_name>>, CNIC: <<groom_cnic>>, Age: <<groom_age>>\\
\textbf{Bride:} <<bride_name>>, daughter of <<bride_father_name>>, CNIC: <<bride_cnic>>, Age: <<bride_age>>

\textbf{Mehr (Dower):} Rs. <<mehr_amount>>/-\\
\textbf{Mode of Payment:} <<mehr_mode>>

\textbf{Conditions:}
<<special_conditions>>

\vspace{1cm}

\noindent\begin{tabular}{p{7cm}p{7cm}}
Bridegroom Signature & Bride/Bride's Wali Signature\\[1cm]
\underline{\hspace{5cm}} & \underline{\hspace{5cm}}\\[0.3cm]
Nikah Registrar (Nikah Khwan) & \\[1cm]
\underline{\hspace{5cm}} & License No: <<registrar_license>>\\
\end{tabular}

\vspace{1cm}
\noindent\small\textit{Registered under Muslim Family Laws Ordinance 1961. Generated by Nizam-e-Qanoon.}

\end{document}
"""
