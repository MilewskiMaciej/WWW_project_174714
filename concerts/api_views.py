from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Concert, Stage
from .serializers import ConcertSerializer, StageSerializer


@api_view(['GET', 'POST'])
def concert_list_create_api(request):
    if request.method == 'GET':
        concerts = Concert.objects.select_related('stage', 'organizer').prefetch_related('sponsors').all()
        serializer = ConcertSerializer(concerts, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    elif request.method == 'POST':
        serializer = ConcertSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
def concert_detail_api(request, pk):
    queryset = Concert.objects.select_related('stage', 'organizer').prefetch_related('sponsors')
    concert = get_object_or_404(queryset, pk=pk)
    if request.method == 'GET':
        serializer = ConcertSerializer(concert)
        return Response(serializer.data, status=status.HTTP_200_OK)
    elif request.method == 'PUT':
        serializer = ConcertSerializer(concert, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    elif request.method == 'PATCH':
        serializer = ConcertSerializer(concert, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    elif request.method == 'DELETE':
        concert.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

@api_view(['GET', 'POST'])
def stage_list_create_api(request):
    if request.method == 'GET':
        stages = Stage.objects.all()
        serializer = StageSerializer(stages, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    elif request.method == 'POST':
        serializer = StageSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
def stage_detail_api(request, pk):
    stage = get_object_or_404(Stage, pk=pk)
    if request.method == 'GET':
        return Response(StageSerializer(stage).data, status=status.HTTP_200_OK)
    elif request.method in ['PUT', 'PATCH']:
        partial = request.method == 'PATCH'
        serializer = StageSerializer(stage, data=request.data, partial=partial)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    elif request.method == 'DELETE':
        if stage.concerts.exists():
            return Response(
                {"error": "Nie można usunąć sceny, która posiada zaplanowane koncerty."}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        stage.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)