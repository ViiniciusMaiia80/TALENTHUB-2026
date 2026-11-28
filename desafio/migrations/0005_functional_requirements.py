import datetime
import uuid

import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models


def backfill_challenge_deadlines(apps, schema_editor):
    Desafio = apps.get_model('desafio', 'Desafio')
    database = schema_editor.connection.alias
    for challenge in Desafio.objects.using(database).all().iterator():
        challenge.data_encerramento = challenge.data_publicacao + datetime.timedelta(
            days=max(challenge.prazo, 1)
        )
        challenge.save(using=database, update_fields=('data_encerramento',))


def backfill_invited_students(apps, schema_editor):
    Interesseprofissional = apps.get_model('desafio', 'Interesseprofissional')
    database = schema_editor.connection.alias
    for invitation in Interesseprofissional.objects.using(database).select_related(
        'participacao'
    ).iterator():
        if invitation.participacao_id:
            invitation.estudante_id = invitation.participacao.estudante_id
            invitation.save(using=database, update_fields=('estudante',))


class Migration(migrations.Migration):

    dependencies = [
        ('desafio', '0004_api_domain_state'),
    ]

    operations = [
        migrations.AddField(
            model_name='perfilestudante',
            name='perfil_publico',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='empresa',
            name='plano',
            field=models.CharField(
                choices=[
                    ('Gratuito', 'Gratuito'),
                    ('Profissional', 'Profissional'),
                    ('Corporativo', 'Corporativo'),
                ],
                default='Gratuito',
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='desafio',
            name='data_publicacao',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AddField(
            model_name='desafio',
            name='data_encerramento',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(backfill_challenge_deadlines, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='desafio',
            name='data_encerramento',
            field=models.DateTimeField(),
        ),
        migrations.AddField(
            model_name='interesseprofissional',
            name='estudante',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='convites_profissionais',
                to='desafio.perfilestudante',
            ),
        ),
        migrations.AlterField(
            model_name='interesseprofissional',
            name='participacao',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                to='desafio.participacao',
            ),
        ),
        migrations.RunPython(backfill_invited_students, migrations.RunPython.noop),
        migrations.CreateModel(
            name='Notificacao',
            fields=[
                (
                    'id',
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ('titulo', models.CharField(max_length=160)),
                ('mensagem', models.TextField()),
                ('criada_em', models.DateTimeField(default=django.utils.timezone.now)),
                ('lida_em', models.DateTimeField(blank=True, null=True)),
                (
                    'participacao',
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='notificacoes',
                        to='desafio.participacao',
                    ),
                ),
                (
                    'usuario',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='notificacoes',
                        to='desafio.usuario',
                    ),
                ),
            ],
            options={
                'db_table': 'notificacao',
                'ordering': ('-criada_em',),
            },
        ),
    ]
