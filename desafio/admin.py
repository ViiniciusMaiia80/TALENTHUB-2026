from django.contrib import admin
from .models import (
    Avaliacao,
    Desafio,
    Empresa,
    Interesseprofissional,
    Notificacao,
    Participacao,
    Perfilestudante,
)
# Register your models here.

@admin.register(Avaliacao)
class AvaliacaoAdmin(admin.ModelAdmin): 
    list_display = ('id', 'nota', 'feedback', 'data_avaliacao', 'participacao')

@admin.register(Desafio)
class DesafioAdmin(admin.ModelAdmin):
    list_display = ('id', 'titulo', 'descricao', 'area', 'prazo', 'tecnologias', 'objetivo', 'requisitos', 'entregaveis', 'criterios_avaliativos', 'status', 'nivel', 'empresa')

@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ('id', 'razao_social', 'plano', 'descricao', 'contato')
    list_filter = ('plano',)


@admin.register(Perfilestudante)
class PerfilestudanteAdmin(admin.ModelAdmin):
    list_display = ('id', 'usuario', 'curso', 'instituicao', 'perfil_publico')
    list_filter = ('perfil_publico',)

@admin.register(Interesseprofissional)
class InteresseprofissionalAdmin(admin.ModelAdmin):
    list_display = ('id', 'mensagem', 'data_envio', 'status', 'empresa', 'participacao')

@admin.register(Participacao)
class ParticipacaoAdmin(admin.ModelAdmin):
    list_display = ('id', 'data_adesao', 'status', 'data_entrega', 'entrega_url', 'estudante', 'desafio', 'empresa')


@admin.register(Notificacao)
class NotificacaoAdmin(admin.ModelAdmin):
    list_display = ('id', 'titulo', 'usuario', 'criada_em', 'lida_em')
    list_filter = ('criada_em', 'lida_em')