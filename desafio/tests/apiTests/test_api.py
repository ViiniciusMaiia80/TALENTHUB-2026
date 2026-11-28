from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from desafio.models import (
    Avaliacao,
    Desafio,
    Interesseprofissional,
    Participacao,
    Reconhecimento,
    Usuario,
)
from desafio.api_views import limite_convites


class TalentHubApiTestCase(APITestCase):
    password = 'Projeto@2026Forte'

    def setUp(self):
        cache.clear()

    def cadastrar_estudante(self, email='estudante@example.com'):
        response = self.client.post(
            '/api/auth/register/student/',
            {
                'nome': 'Ana Silva',
                'email': email,
                'senha': self.password,
                'curso': 'Análise e Desenvolvimento de Sistemas',
                'instituicao': 'Universidade Teste',
                'area_interesse': 'Dados',
                'competencias': ['Python', 'SQL'],
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data['token']

    def cadastrar_empresa(self, email='empresa@example.com'):
        response = self.client.post(
            '/api/auth/register/company/',
            {
                'razao_social': 'Tech Teste',
                'email': email,
                'senha': self.password,
                'area_atuacao': 'Tecnologia',
                'descricao': 'Empresa para testes.',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data['token']

    def publicar_desafio(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        response = self.client.post(
            '/api/challenges/',
            {
                'titulo': 'Dashboard de vendas',
                'descricao': 'Criar um dashboard de indicadores.',
                'area': 'Dados',
                'prazo': 7,
                'tecnologias': ['Python', 'SQL'],
                'objetivo': 'Analisar vendas.',
                'requisitos': 'Documentar as decisões.',
                'entregaveis': 'Projeto e documentação.',
                'criterios_avaliativos': 'Clareza e qualidade.',
                'nivel': 'Intermediário',
            },
            format='json',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['nivel'], 'Intermediário')
        return response.data['id']

    def test_student_can_register_and_login_with_hashed_password(self):
        token = self.cadastrar_estudante()
        self.client.credentials()

        response = self.client.post(
            '/api/auth/login/',
            {'email': 'ESTUDANTE@example.com', 'senha': self.password},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.assertNotEqual(response.data['token'], token)
        self.assertEqual(response.data['usuario']['tipo_perfil'], 'estudante')
        self.assertEqual(response.data['usuario']['perfil']['competencias'], ['Python', 'SQL'])
        self.assertNotEqual(
            Usuario.objects.get(email='estudante@example.com').senha_hash,
            self.password,
        )

    def test_company_can_load_empty_dashboard_after_login(self):
        self.cadastrar_empresa()
        self.client.credentials()
        login = self.client.post(
            '/api/auth/login/',
            {'email': 'empresa@example.com', 'senha': self.password},
            format='json',
        )
        self.assertEqual(login.status_code, 200, login.data)
        self.assertEqual(login.data['usuario']['tipo_perfil'], 'empresa')

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login.data['token']}"
        )
        dashboard = self.client.get('/api/dashboard/')

        self.assertEqual(dashboard.status_code, 200, dashboard.data)
        self.assertEqual(dashboard.data['indicadores']['desafios_publicados'], 0)
        self.assertEqual(dashboard.data['desafios'], [])
        self.assertEqual(dashboard.data['entregas_pendentes'], [])

    def test_complete_student_company_challenge_workflow(self):
        company_token = self.cadastrar_empresa()
        challenge_id = self.publicar_desafio(company_token)

        listing = self.client.get('/api/challenges/?area=Dados&tecnologia=Python')
        self.assertEqual(listing.status_code, 200, listing.data)
        self.assertEqual(len(listing.data), 1)
        self.assertEqual(listing.data[0]['status'], 'Aberto')

        student_token = self.cadastrar_estudante()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {student_token}')
        enrollment = self.client.post(
            f'/api/challenges/{challenge_id}/participate/',
            {},
            format='json',
        )
        self.assertEqual(enrollment.status_code, 201, enrollment.data)
        participation_id = enrollment.data['id']

        duplicate = self.client.post(
            f'/api/challenges/{challenge_id}/participate/',
            {},
            format='json',
        )
        self.assertEqual(duplicate.status_code, 400)

        submission = self.client.post(
            f'/api/participations/{participation_id}/submit/',
            {'entrega_url': 'https://github.com/aluno/dashboard'},
            format='json',
        )
        self.assertEqual(submission.status_code, 200, submission.data)
        self.assertEqual(submission.data['status'], 'Submetido')

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {company_token}')
        challenge = Desafio.objects.get(pk=challenge_id)
        challenge.data_encerramento = timezone.now() - timedelta(seconds=1)
        challenge.save(update_fields=('data_encerramento',))
        evaluation = self.client.post(
            f'/api/participations/{participation_id}/evaluate/',
            {
                'nota': '9.50',
                'feedback': 'Boa análise e documentação.',
                'reconhecimento_tipo': 'Badge',
                'competencias': ['Python', 'Análise de dados'],
            },
            format='json',
        )
        self.assertEqual(evaluation.status_code, 200, evaluation.data)
        self.assertEqual(evaluation.data['status'], 'Avaliado')
        self.assertTrue(Avaliacao.objects.filter(participacao_id=participation_id).exists())
        self.assertTrue(Reconhecimento.objects.filter(participacao_id=participation_id).exists())

        company_dashboard = self.client.get('/api/dashboard/')
        self.assertEqual(company_dashboard.status_code, 200, company_dashboard.data)
        self.assertEqual(
            company_dashboard.data['indicadores']['entregas_recebidas'],
            1,
        )
        self.assertEqual(
            company_dashboard.data['indicadores']['avaliacoes_pendentes'],
            0,
        )

        invitation = self.client.post(
            f'/api/participations/{participation_id}/interest/',
            {'mensagem': 'Gostaríamos de conversar sobre uma vaga de estágio.'},
            format='json',
        )
        self.assertEqual(invitation.status_code, 201, invitation.data)
        self.assertEqual(invitation.data['status'], 'Novo convite')
        invitation_id = invitation.data['id']

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {student_token}')
        response = self.client.post(
            f'/api/opportunities/{invitation_id}/respond/',
            {'resposta': 'Aceito'},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], 'Aceito')
        self.assertEqual(Interesseprofissional.objects.count(), 1)
        student_dashboard = self.client.get('/api/dashboard/')
        self.assertEqual(student_dashboard.status_code, 200, student_dashboard.data)
        self.assertEqual(
            student_dashboard.data['indicadores']['desafios_concluidos'],
            1,
        )
        self.assertEqual(student_dashboard.data['indicadores']['badges'], 1)
        self.assertEqual(student_dashboard.data['indicadores']['oportunidades'], 1)

    def test_challenge_filter_strategies_and_invalid_deadline(self):
        company_token = self.cadastrar_empresa()
        self.publicar_desafio(company_token)

        listing = self.client.get(
            '/api/challenges/?q=Dashboard&area=Dados&nivel=Intermediário'
            '&tecnologia=Python&empresa=Tech&prazo=7'
        )
        self.assertEqual(listing.status_code, 200, listing.data)
        self.assertEqual(len(listing.data), 1)

        invalid_deadline = self.client.get('/api/challenges/?prazo=uma-semana')
        self.assertEqual(invalid_deadline.status_code, 400)
        self.assertIn('prazo', invalid_deadline.data)

    def test_company_cannot_evaluate_another_companys_participation(self):
        original_company = self.cadastrar_empresa()
        challenge_id = self.publicar_desafio(original_company)
        student_token = self.cadastrar_estudante()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {student_token}')
        enrollment = self.client.post(
            f'/api/challenges/{challenge_id}/participate/',
            {},
            format='json',
        )
        self.assertEqual(enrollment.status_code, 201, enrollment.data)
        participation_id = enrollment.data['id']

        other_company = self.cadastrar_empresa('outra-empresa@example.com')
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {other_company}')
        response = self.client.post(
            f'/api/participations/{participation_id}/evaluate/',
            {'nota': '8.00', 'feedback': 'Avaliação não autorizada.'},
            format='json',
        )
        self.assertEqual(response.status_code, 404)

    def test_deadline_closes_enrollment_and_delays_evaluation(self):
        company_token = self.cadastrar_empresa()
        challenge_id = self.publicar_desafio(company_token)
        student_token = self.cadastrar_estudante()
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {student_token}')
        enrollment = self.client.post(
            f'/api/challenges/{challenge_id}/participate/',
            {},
            format='json',
        )
        self.assertEqual(enrollment.status_code, 201, enrollment.data)
        participation_id = enrollment.data['id']
        submission = self.client.post(
            f'/api/participations/{participation_id}/submit/',
            {'entrega_url': 'https://github.com/aluno/dashboard'},
            format='json',
        )
        self.assertEqual(submission.status_code, 200, submission.data)

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {company_token}')
        too_early = self.client.post(
            f'/api/participations/{participation_id}/evaluate/',
            {'nota': '8.00', 'feedback': 'Feedback antes do prazo.'},
            format='json',
        )
        self.assertEqual(too_early.status_code, 400)
        challenge = Desafio.objects.get(pk=challenge_id)
        challenge.data_encerramento = timezone.now() - timedelta(seconds=1)
        challenge.save(update_fields=('data_encerramento',))

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.cadastrar_estudante("novo@example.com")}')
        closed_enrollment = self.client.post(
            f'/api/challenges/{challenge_id}/participate/',
            {},
            format='json',
        )
        self.assertEqual(closed_enrollment.status_code, 400)

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {company_token}')
        evaluation = self.client.post(
            f'/api/participations/{participation_id}/evaluate/',
            {'nota': '8.00', 'feedback': 'Avaliação após o prazo.'},
            format='json',
        )
        self.assertEqual(evaluation.status_code, 200, evaluation.data)

    def test_recognition_threshold_and_feedback_notification(self):
        company_token = self.cadastrar_empresa()
        challenge_id = self.publicar_desafio(company_token)
        challenge = Desafio.objects.get(pk=challenge_id)
        participants = []
        for index, score in enumerate(('6.99', '7.00')):
            student_token = self.cadastrar_estudante(f'estudante-{index}@example.com')
            self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {student_token}')
            enrollment = self.client.post(
                f'/api/challenges/{challenge_id}/participate/',
                {},
                format='json',
            )
            participation_id = enrollment.data['id']
            submission = self.client.post(
                f'/api/participations/{participation_id}/submit/',
                {'entrega_url': f'https://github.com/aluno/projeto-{index}'},
                format='json',
            )
            self.assertEqual(submission.status_code, 200, submission.data)
            participants.append((student_token, participation_id, score))

        challenge.data_encerramento = timezone.now() - timedelta(seconds=1)
        challenge.save(update_fields=('data_encerramento',))
        deadline = timezone.now() - timedelta(days=1)
        challenge.data_encerramento = deadline
        challenge.save(update_fields=('data_encerramento',))
        for index, (student_token, participation_id, score) in enumerate(participants):
            participation = Participacao.objects.get(pk=participation_id)
            participation.data_entrega = timezone.now() - timedelta(
                days=2 if index == 0 else 0,
                hours=0 if index == 0 else 12,
            )
            participation.save(update_fields=('data_entrega',))
            self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {company_token}')
            evaluation = self.client.post(
                f'/api/participations/{participation_id}/evaluate/',
                {'nota': score, 'feedback': f'Feedback da nota {score}.'},
                format='json',
            )
            self.assertEqual(evaluation.status_code, 200, evaluation.data)
            self.assertEqual(
                Reconhecimento.objects.filter(participacao_id=participation_id).count(),
                1 if score == '7.00' else 0,
            )

            self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {student_token}')
            notifications = self.client.get('/api/notifications/')
            self.assertEqual(notifications.status_code, 200, notifications.data)
            self.assertEqual(len(notifications.data), 1)
            self.assertIn('Feedback recebido', notifications.data[0]['titulo'])
            if index == 0:
                student_dashboard = self.client.get('/api/dashboard/')
                self.assertEqual(
                    student_dashboard.data['indicadores']['entregas_no_prazo'],
                    1,
                )
                self.assertEqual(
                    student_dashboard.data['indicadores']['entregas_atrasadas'],
                    0,
                )
            else:
                student_dashboard = self.client.get('/api/dashboard/')
                self.assertEqual(
                    student_dashboard.data['indicadores']['entregas_no_prazo'],
                    0,
                )
                self.assertEqual(
                    student_dashboard.data['indicadores']['entregas_atrasadas'],
                    1,
                )

    def test_company_plan_invitation_limits_match_article(self):
        self.assertEqual(limite_convites('Gratuito'), 3)
        self.assertEqual(limite_convites('Profissional'), 15)
        self.assertEqual(limite_convites('Corporativo'), 50)

    def test_public_profile_search_invites_and_free_plan_limit(self):
        company_token = self.cadastrar_empresa()
        student_tokens = []
        profiles = []
        for index in range(4):
            token = self.cadastrar_estudante(f'public-{index}@example.com')
            student_tokens.append(token)
            usuario = Usuario.objects.get(email=f'public-{index}@example.com')
            profile = usuario.perfilestudante
            profile.perfil_publico = index != 3
            profile.save(update_fields=('perfil_publico',))
            profiles.append(profile)

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {company_token}')
        search = self.client.get('/api/talents/?area=Dados&competencia=Python')
        self.assertEqual(search.status_code, 200, search.data)
        self.assertEqual(len(search.data), 3)
        self.assertNotIn('public-3@example.com', str(search.data))

        for profile in profiles[:3]:
            invitation = self.client.post(
                f'/api/talents/{profile.id}/interest/',
                {'mensagem': 'Vamos conversar sobre uma oportunidade.'},
                format='json',
            )
            self.assertEqual(invitation.status_code, 201, invitation.data)

        over_limit = self.client.post(
            f'/api/talents/{profiles[0].id}/interest/',
            {'mensagem': 'Convite duplicado.'},
            format='json',
        )
        self.assertEqual(over_limit.status_code, 400)
        self.assertIn('convites pendentes', str(over_limit.data).lower())

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {student_tokens[0]}')
        invitations = self.client.get('/api/opportunities/')
        self.assertEqual(invitations.status_code, 200, invitations.data)
        self.assertEqual(len(invitations.data), 1)
        response = self.client.post(
            f"/api/opportunities/{invitations.data[0]['id']}/respond/",
            {'resposta': 'Aceito'},
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)
